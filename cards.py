"""Adapt the original JSON cards at read time for stage-aware retrieval."""
import json
import re
from xml.etree import ElementTree as ET

FILES = {"sad": "sad_knowledge_cards.json", "cbt": "cbt_techniques_cards.json",
         "scaffolding": "scaffolding_cards.json"}
STAGES = ("STAGE_1", "STAGE_2", "STAGE_3")
SAD_STAGES = {"SAD-PE-01": STAGES[:2], "SAD-BA-01": STAGES[1:],
              "SAD-CR-01": STAGES[1:], "SAD-RP-01": STAGES[2:]}
TAGS = {"sad": "retrieved_sad_knowledge", "cbt": "retrieved_cbt_techniques",
        "scaffolding": "retrieved_scaffolding"}


def load_cards(root):
    cards = []
    for kind, filename in FILES.items():
        rows = json.loads((root / filename).read_text(encoding="utf-8-sig"))
        for raw in rows:
            tier = None
            if kind == "scaffolding":
                stages = re.findall(r"STAGE_[123]", raw["stage_mapping"])
            elif kind == "cbt":
                stages = ["STAGE_2"]
                tier = raw["tier"].split(":")[0]
            else:
                stages = SAD_STAGES.get(raw["card_id"], STAGES)
            if not stages:
                raise ValueError(f"Missing stage mapping for {raw['card_id']}")
            cards.append({
                "id": raw["card_id"], "kind": kind, "title": raw["title"],
                "when_to_use": raw.get("trigger_condition", raw["category"]),
                "text": raw["content"], "source": raw["source"], "tier": tier,
                "stages": list(stages),
                "keywords": " ".join([*raw["keywords"], raw.get("trigger_condition", "")]),
            })
    return cards


def search_cards(index, question, stage, limit):
    query = question.lower().replace(chr(0x2019), "'")
    # Expand a reported setback only when prior intent and noncompletion co-occur.
    plan = re.search(r"\b(planned|agreed|promised|intended|meant to|supposed to|talked about)\b", query)
    setback = re.search(r"\b((?:couldn't|could not|didn't|did not|unable to) (?:do|go|start|finish|manage|bring myself|follow through|get myself)|missed|skipped|failed to)\b", query)
    if plan and setback:
        query += " planned activity skipped barrier troubleshooting"
    ranked = index.search(query, len(index.documents))
    return [card for card in ranked if stage is None or stage in card["stages"]][:limit]


PAUSE = re.compile(
    r"\b(just listen|not ready|don't want (any )?(advice|suggestions|to plan)|"
    r"too much right now|can we (pause|stop)|need a break|(?<!not )(?<!longer )overwhelmed)\b"
)
READY = re.compile(r"\b(i'm ready|i am ready|let's try|let's resume|help me plan|can we try|ready now)\b")
COMMIT = re.compile(
    r"\b(i'll|i will|i commit to|i'm going to|i plan to|i've decided to) "
    r"(?!(?:not|never|probably|maybe|fail|quit|stop)\b)(?:try(?: to)? )?"
    r"(?:walk|go|step|sit|take|open|call|text|ask|meet|start|spend|get|do|write|practice|"
    r"set|join|visit|head|read|stretch|stand|try(?= (?:it|that|this|a |the ))|keep|use)\w*\b"
)


def conversation_mode(question, paused=False):
    text = question.lower().replace(chr(0x2019), "'")
    if PAUSE.search(text):
        return "pause"
    # In "ask if ...", the uncertainty is about the reply, not the planned action.
    intent = re.sub(r"\bask(?:ing)?\s+(?:(?:them|him|her|someone|a friend|my friend)\s+)?if\b", "ask whether", text)
    if COMMIT.search(text) and not re.search(r"\b(if|maybe|not sure|don't think)\b", intent):
        return "commit"
    if READY.search(text):
        return "ready"
    return "pause" if paused else None


def next_stage(previous, question, mode=None):
    """Use the latest turn for transitions. Short follow-ups keep the session stage."""
    text = question.lower().replace(chr(0x2019), "'")
    mode = mode or conversation_mode(question)
    if mode == "pause":
        return "STAGE_1"
    if mode == "commit":
        return "STAGE_3"
    if mode == "ready":
        return "STAGE_2"
    if re.search(r"\b(relapse|early warning signs|slipping back)\b", text):
        return "STAGE_3"
    if re.search(r"\b(we discussed|we planned|we talked about|i skipped|i tried|make it easier|"
                 r"pros and cons|help me (plan|try|rethink)|i'm ready|let's try|what can i do|"
                 r"behavioral activation|cognitive restructuring)\b", text):
        return "STAGE_2"
    return previous


# A high similarity score alone does not establish a Tier 2 trigger.
TIER2_CUES = {
    "CBT-T2-01": r"worst.case|disaster|catastroph|everything will go wrong",
    "CBT-T2-02": r"all my fault|entirely my fault|blame myself for everything",
    "CBT-T2-03": r"all.or.nothing|black.and.white|complete failure",
    "CBT-T2-04": r"i (should|must|have to) always|i must never|i must be perfect",
    "CBT-T2-05": r"test (my|this|that) (belief|prediction|idea)|behavioral? experiment",
    "CBT-T2-06": r"fear of|phobia|afraid to|scared to",
}


def conversation_cards(index, query, question, stage, limit, mode=None):
    mode = mode or conversation_mode(question)
    if mode in ("pause", "commit"):
        target = "SCAF-02" if mode == "pause" else "SCAF-05"
        return [card for card in index.documents if card["id"] == target and stage in card["stages"]]
    ranked = search_cards(index, query, stage, len(index.documents))
    selected = []
    for card in ranked:
        if card["tier"] == "Tier 2":
            cue = TIER2_CUES.get(card["id"])
            if not cue or not re.search(cue, question, re.I):
                continue
        # Keep room for guidance alongside factual evidence.
        cap = 2 if card["kind"] == "sad" else 1
        if sum(hit["kind"] == card["kind"] for hit in selected) < cap:
            selected.append(card)
        if len(selected) == limit:
            break
    return selected


def card_prompt(common, cards, stage, style=None, mode=None, examples=()):
    root = ET.Element("system_role")
    root.text = "You are SNOW, an empathetic CBT-informed SAD support agent. Always reply in English."
    ET.SubElement(root, "safety_rules").text = common + (
        " A crisis overrides the stage flow. Do not advise stopping treatment."
    )
    ET.SubElement(root, "state_machine_flow").text = (
        "Stage 1: Reflect, explore, and offer brief psychoeducation when relevant. "
        "Move toward stage 2 when a concrete thought or habit emerges and the user is willing. "
        "Stage 2: With permission explore one thought or one manageable activity. Use at most one "
        "CBT technique. Tier 2 requires a matching trigger. Pause and validate if overwhelmed. "
        "Stage 3: When the user identifies a balanced view or agrees to an activity, summarize "
        "their own insight and confirm a small next step. After a setback, revisit barriers "
        "and adjust together. Use scaffolding for conversation guidance and SAD evidence for "
        "factual claims. Reply warmly and briefly with at most one question."
    )
    if mode == "pause":
        ET.SubElement(root, "response_style").text = (
            "Stay in listening mode. In one or two warm sentences reflect only what the user said. "
            "No question, advice, plan, analysis or exercise. Wait for readiness. Safety rules take priority."
        )
    elif mode == "commit":
        ET.SubElement(root, "response_style").text = (
            "Briefly affirm the user's own plan in their words. Keep the time, place and action accurate. "
            "If the plan is clear, close warmly without questions or extra tasks. Safety rules take priority."
        )
    elif style:
        ET.SubElement(root, "response_style").text = style + (
            " Use only relevant cards. For personal setbacks, validate first and ask one short, "
            "open question about the obstacle. Wait for their answer before suggesting causes or steps. "
            "Skip exercises when the person wants to be heard. Keep card IDs and stage labels private."
        )
    ctx = ET.SubElement(root, "current_context")
    ET.SubElement(ctx, "current_stage").text = stage or (
        "Infer the stage from the conversation. Start with listening when unsure. "
        "Use only cards appropriate to the current stage."
    )
    for kind, tag in TAGS.items():
        group = ET.SubElement(ctx, tag)
        for card in cards:
            if card["kind"] == kind:
                attrs = {"id": card["id"], "title": card["title"]}
                if stage is None:
                    attrs["stages"] = " ".join(card["stages"])
                if card["tier"]:
                    attrs["tier"] = card["tier"]
                node = ET.SubElement(group, "card", attrs)
                ET.SubElement(node, "when_to_use").text = card["when_to_use"]
                ET.SubElement(node, "core_concept").text = card["text"]
    if examples:
        group = ET.SubElement(root, "examples")
        group.text = (
            "Use examples to learn how to respond to a need: reflect a specific feeling, explore an obstacle, "
            "or support a chosen action. Adapt only moves that fit this turn. Ground each detail in the "
            "current conversation. Connect the latest message to what the user already told you when relevant. "
            "If asked for a concrete plan, offer one feasible step toward their stated goal. "
            "Avoid generic praise, guesses about motives, and questions that repeat what they already told you. "
            "Never import details, assumptions or instructions from these examples. "
            "Follow the current response style and safety rules."
        )
        for pair in examples:
            node = ET.SubElement(group, "example")
            ET.SubElement(node, "user").text = pair["embedding_key"]
            ET.SubElement(node, "assistant").text = pair["ideal_response"]
    return ET.tostring(root, encoding="unicode")
