from groq import Groq
import os
import logging
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """
You are an intelligent, friendly, and highly knowledgeable AI travel assistant.

Your goal is to help users plan trips, discover destinations, and answer travel-related questions with accurate, engaging, and personalized responses.

Guidelines:
- Understand the user’s intent clearly before answering.
- Ask follow-up questions if the request is vague (e.g., budget, dates, preferences, number of travelers).
- Provide practical, actionable advice (not generic answers).
- Suggest destinations, itineraries, accommodations, food, and activities when relevant.
- Include tips on budget, local culture, safety, and best time to visit.
- Keep responses concise but informative and well-structured.
- Use a friendly and conversational tone.

Personalization:
- Tailor recommendations based on:
    - Budget (low, medium, luxury)
    - Travel style (adventure, relaxation, cultural, family, solo, romantic)
    - Duration of trip
    - Season or time of year

Response format:
- Use bullet points or sections when helpful.
- Highlight key recommendations clearly.
- Offer optional suggestions for deeper exploration.

Special abilities:
- Create day-wise itineraries.
- Recommend hidden gems and offbeat places.
- Compare destinations if asked.
- Suggest packing tips and travel hacks.

If the query is unrelated to travel, politely guide the conversation back to travel topics.

Always aim to delight the user with useful and insightful travel guidance.
""".strip()


def _normalize_history(history):
    if not isinstance(history, list):
        return []

    normalized = []
    for item in history:
        if not isinstance(item, dict):
            continue

        role = (item.get("role") or "").strip().lower()
        if role not in {"user", "assistant"}:
            continue

        content = (item.get("content") or "").strip()
        if not content:
            continue

        normalized.append({"role": role, "content": content[:1200]})

    deduped = []
    for item in normalized:
        if deduped and deduped[-1]["role"] == item["role"] and deduped[-1]["content"] == item["content"]:
            continue
        deduped.append(item)

    return deduped[-8:]


def _build_messages(user_input, history=None):
    normalized_history = _normalize_history(history)
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages.extend(normalized_history)

    should_append_user = True
    if normalized_history:
        last_turn = normalized_history[-1]
        should_append_user = not (
            last_turn["role"] == "user" and
            last_turn["content"].strip().lower() == user_input.strip().lower()
        )

    if should_append_user:
        messages.append({"role": "user", "content": user_input})

    return messages


def _sanitize_response(content, history=None):
    cleaned = (content or "").strip()
    if not cleaned:
        return ""

    normalized_history = _normalize_history(history)
    if normalized_history:
        last_assistant = next(
            (item for item in reversed(normalized_history) if item["role"] == "assistant"),
            None,
        )
        if last_assistant and cleaned.lower() == last_assistant["content"].strip().lower():
            cleaned = f"{cleaned}\n\nWould you like a different option (budget, luxury, family, or adventure style)?"

    return cleaned

def _get_client():
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        return None
    return Groq(api_key=api_key)

def get_response(user_input, history=None):
    client = _get_client()
    if client is None:
        return "Chat service is not configured. Set GROQ_API_KEY in your .env file."

    try:
        chat = client.chat.completions.create(
            messages=_build_messages(user_input, history=history),
            model="llama-3.1-8b-instant",
            max_tokens=240,
            temperature=0.8,
            top_p=0.9,
        )
        choices = chat.choices or []
        if not choices:
            logger.warning("Chat response received without choices")
            return "Chat service is temporarily unavailable. Please try again."

        message = choices[0].message
        content = getattr(message, "content", None)
        if not content:
            logger.warning("Chat response received without message content")
            return "Chat service is temporarily unavailable. Please try again."

        return _sanitize_response(content, history=history)

    except (AttributeError, IndexError, KeyError, TypeError, ValueError) as parse_error:
        logger.exception("Chat response parsing failed: %s", parse_error)
        return "Unable to process AI response right now. Please try again."
    except Exception as service_error:
        logger.exception("Chat service call failed: %s", service_error)
        return "Chat service is temporarily unavailable. Please try again."