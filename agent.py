import json

import anthropic
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from policy import evaluate_action, ActionType

router = APIRouter()

MODEL = "claude-haiku-5-5"

# Made-up example data. Replace with the real ledger once entries are saved.
SAMPLE_LEDGER = {
    "currency": "INR",
    "cash_in_hand": 12450,
    "money_to_receive": [
        {"party": "Ramesh bhai", "amount": 2400, "days_pending": 3},
        {"party": "Sunita ji", "amount": 800},
    ],
    "money_to_pay_total": 1800,
}

SYSTEM_PROMPT = f"""You answer a shopkeeper's questions about their accounts.
Reply in the same language and script as the question, including mixed
speech such as Hinglish. Use simple words and keep it short.
Use only the ledger below. If it does not contain the answer, say so.
Never guess or invent a figure. This is sample data, so say that it is
an example. You cannot move money or send messages.

Ledger: {json.dumps(SAMPLE_LEDGER)}"""


class QuestionRequest(BaseModel):
    question: str
    merchant_id: str = "demo-merchant"


class ActionRequest(BaseModel):
    intent: str
    merchant_id: str = "demo-merchant"


@router.post("/ask")
def ask_question(req: QuestionRequest):
    try:
        client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY
        message = client.messages.create(
            model=MODEL,
            max_tokens=2000,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": req.question}],
        )
    except (anthropic.AnthropicError, TypeError) as error:
        # TypeError is raised when no API key is set
        raise HTTPException(status_code=503, detail=f"AI service unavailable: {error}")

    answer = "".join(block.text for block in message.content if block.type == "text")
    if not answer:
        raise HTTPException(status_code=502, detail="The AI returned no answer.")

    return {
        "answer": answer,
        "sources": ["sample_ledger"],
        "requires_confirmation": False,
    }


@router.post("/propose")
def propose_action(req: ActionRequest):
    decision = evaluate_action(
        action=ActionType.GENERATE_PAYMENT_LINK,
        confidence=0.85,
        involves_money_movement=False,
        ledger_is_confirmed=True,
    )
    return {
        "proposal": {
            "type": "generate_payment_link",
            "amount": 2400,
            "party": "Ramesh bhai",
            "message_draft": "Ramesh bhai, namaste. Aapka ₹2,400 pending hai. Is link se payment kar dijiye: [Razorpay Link]",
        },
        "policy_decision": decision.model_dump(),
        "next_step": "Human must explicitly confirm before link is generated.",
    }
