import json
import urllib.request

from ask_sdk_core.skill_builder import SkillBuilder
from ask_sdk_core.utils import is_request_type, is_intent_name

API_KEY = "PASTE_YOUR_KEY_HERE"  # never share this file once the key is in it
MODEL = "claude-haiku-5-5"       # fast model: Alexa only waits about 8 seconds
SYSTEM = ("You are a voice assistant on a smart speaker. Answer in at most "
          "three short spoken sentences. No lists, markdown or emojis.")


def ask_claude(messages):
    body = json.dumps({"model": MODEL, "max_tokens": 300,
                       "system": SYSTEM, "messages": messages}).encode()
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages", data=body,
        headers={"x-api-key": API_KEY,
                 "anthropic-version": "2023-06-01",
                 "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=6) as res:
        data = json.load(res)
    return "".join(b["text"] for b in data["content"] if b["type"] == "text")


def reply(handler_input, text):
    # .ask() keeps the microphone open for a follow-up question
    return (handler_input.response_builder.speak(text)
            .ask("Anything else?").response)


sb = SkillBuilder()


@sb.request_handler(can_handle_func=is_request_type("LaunchRequest"))
def launch(handler_input):
    return reply(handler_input, "Claude here. Say: tell me, then your question.")


@sb.request_handler(can_handle_func=is_intent_name("AskClaudeIntent"))
def ask(handler_input):
    question = handler_input.request_envelope.request.intent.slots["question"].value
    if not question:
        return reply(handler_input, "I didn't catch that.")
    session = handler_input.attributes_manager.session_attributes
    history = session.get("history", [])
    messages = history + [{"role": "user", "content": question}]
    try:
        answer = ask_claude(messages)
    except Exception as err:
        print("Claude API error:", err)
        return reply(handler_input, "Sorry, I couldn't reach Claude.")
    if not answer:
        return reply(handler_input, "I got an empty answer. Try again.")
    session["history"] = (messages + [{"role": "assistant", "content": answer}])[-6:]
    # speak() is read as SSML, so escape special characters
    safe = answer.replace("&", "and").replace("<", " ").replace(">", " ")
    return reply(handler_input, safe)


@sb.request_handler(can_handle_func=lambda h: is_intent_name("AMAZON.StopIntent")(h)
                    or is_intent_name("AMAZON.CancelIntent")(h))
def stop(handler_input):
    return (handler_input.response_builder.speak("Bye.")
            .set_should_end_session(True).response)


@sb.request_handler(can_handle_func=is_request_type("SessionEndedRequest"))
def ended(handler_input):
    return handler_input.response_builder.response


@sb.request_handler(can_handle_func=lambda h: True)
def fallback(handler_input):
    return reply(handler_input, "Say: tell me, then your question.")


lambda_handler = sb.lambda_handler()
