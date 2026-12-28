import json
import uuid
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session, joinedload
from app.api.deps import get_current_user
from app.core.database import SessionLocal, get_db
from app.models import Conversation, Message, User
from app.schemas.schemas import ChatRequest, ConversationOut, MessageOut
from app.services.genie_agent import run_genie_stream

router = APIRouter(prefix="/api/v1/chat", tags=["Genie AI Chat"])


def _serialize_conversation(conv: Conversation) -> ConversationOut:
    return ConversationOut(
        id=conv.id,
        title=conv.title,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        messages=[
            MessageOut(
                id=m.id,
                role=m.role,
                content=m.content,
                tool_calls=m.tool_calls_json or [],
                recommendations=m.recommendations_json or [],
                created_at=m.created_at,
            )
            for m in conv.messages
        ],
    )


@router.get("/conversations", response_model=List[ConversationOut])
def list_conversations(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    convs = (
        db.query(Conversation)
        .options(joinedload(Conversation.messages))
        .filter(Conversation.user_id == current_user.id)
        .order_by(Conversation.updated_at.desc())
        .all()
    )
    return [_serialize_conversation(c) for c in convs]


@router.post("/conversations", response_model=ConversationOut, status_code=status.HTTP_201_CREATED)
def create_conversation(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    conv = Conversation(id=str(uuid.uuid4()), user_id=current_user.id, title="New Food Chat")
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return _serialize_conversation(conv)


@router.get("/conversations/{conversation_id}", response_model=ConversationOut)
def get_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = (
        db.query(Conversation)
        .options(joinedload(Conversation.messages))
        .filter(Conversation.id == conversation_id, Conversation.user_id == current_user.id)
        .first()
    )
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    return _serialize_conversation(conv)


@router.post("/stream")
async def chat_stream(
    payload: ChatRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
):
    auth_header = request.headers.get("authorization") or ""
    user_token = auth_header[7:].strip() if auth_header.lower().startswith("bearer ") else ""

    db = SessionLocal()
    try:
        conv_id = payload.conversation_id
        if conv_id:
            conv = (
                db.query(Conversation)
                .filter(Conversation.id == conv_id, Conversation.user_id == current_user.id)
                .first()
            )
            if not conv:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
        else:
            title = payload.message.strip()[:50] + ("..." if len(payload.message.strip()) > 50 else "")
            conv = Conversation(id=str(uuid.uuid4()), user_id=current_user.id, title=title or "Food Chat")
            db.add(conv)
            db.commit()
            conv_id = conv.id

        user_msg = Message(
            id=str(uuid.uuid4()),
            conversation_id=conv_id,
            role="user",
            content=payload.message.strip(),
            tool_calls_json=[],
            recommendations_json=[],
        )
        db.add(user_msg)
        db.commit()
    finally:
        db.close()

    async def sse_generator():
        full_text_parts: List[str] = []
        final_tools = []
        final_recs = []

        yield f"event: meta\ndata: {json.dumps({'conversation_id': conv_id})}\n\n"

        async for ev in run_genie_stream(payload.message, user_token):
            ev_type = ev.get("type")
            if ev_type == "token":
                full_text_parts.append(ev.get("text", ""))
                yield f"event: token\ndata: {json.dumps({'text': ev.get('text', '')})}\n\n"
            elif ev_type == "tool_start":
                yield f"event: tool_start\ndata: {json.dumps(ev)}\n\n"
            elif ev_type == "tool_result":
                yield f"event: tool_result\ndata: {json.dumps(ev)}\n\n"
            elif ev_type == "recommendations":
                final_recs = ev.get("items", [])
                yield f"event: recommendations\ndata: {json.dumps(ev)}\n\n"
            elif ev_type == "cart_updated":
                yield f"event: cart_updated\ndata: {json.dumps({'updated': True})}\n\n"
            elif ev_type == "done":
                final_tools = ev.get("tool_calls", [])
                if ev.get("recommendations"):
                    final_recs = ev["recommendations"]

        assistant_msg_id = str(uuid.uuid4())
        save_db = SessionLocal()
        try:
            save_db.add(
                Message(
                    id=assistant_msg_id,
                    conversation_id=conv_id,
                    role="assistant",
                    content="".join(full_text_parts),
                    tool_calls_json=final_tools,
                    recommendations_json=final_recs,
                )
            )
            save_db.commit()
        finally:
            save_db.close()

        yield f"event: done\ndata: {json.dumps({'conversation_id': conv_id, 'message_id': assistant_msg_id, 'tool_calls': final_tools, 'recommendations': final_recs})}\n\n"

    return StreamingResponse(sse_generator(), media_type="text/event-stream")
