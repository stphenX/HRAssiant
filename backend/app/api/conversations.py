import json

from fastapi import APIRouter, Depends, HTTPException
from openai import OpenAI
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_db
from app.models import Conversation
from app.schemas import ChatRequest, ChatResponse, Citation, ConversationResponse, MessageResponse
from app.services.agent import (
    AgentError, AgentModelError, ConversationNotFoundError, ResumeAgent,
    create_conversation, get_conversation_messages,
)

router = APIRouter(prefix='/api', tags=['conversations'])


def get_resume_agent(settings: Settings = Depends(get_settings), db: Session = Depends(get_db)) -> ResumeAgent:
    if not settings.model_configured:
        raise HTTPException(status_code=503, detail={'code': 'MODEL_NOT_CONFIGURED', 'message': '请先在服务端 .env 中配置完整的模型接口。'})
    client = OpenAI(api_key=settings.model_api_key, base_url=settings.model_base_url)
    return ResumeAgent(db, client, settings.model_name or '')


@router.post('/conversations', status_code=201)
def new_conversation(db: Session = Depends(get_db)):
    conversation = create_conversation(db)
    return {'id': conversation.id}


@router.get('/conversations/{conversation_id}', response_model=ConversationResponse)
def conversation_history(conversation_id: str, db: Session = Depends(get_db)):
    if not db.get(Conversation, conversation_id):
        raise HTTPException(status_code=404, detail={'code': 'CONVERSATION_NOT_FOUND', 'message': '对话不存在。'})
    messages = []
    for message in get_conversation_messages(db, conversation_id):
        citations = [Citation(**item) for item in json.loads(message.citations_json or '[]')]
        messages.append(MessageResponse(id=message.id, role=message.role, content=message.content, citations=citations))
    return ConversationResponse(id=conversation_id, messages=messages)


@router.post('/chat', response_model=ChatResponse)
def chat(request: ChatRequest, agent: ResumeAgent = Depends(get_resume_agent)):
    try:
        result = agent.chat(request.conversation_id, request.message)
        return ChatResponse(answer=result.answer, citations=result.citations, conversation_id=result.conversation_id)
    except ConversationNotFoundError as exc:
        raise HTTPException(status_code=404, detail={'code': 'CONVERSATION_NOT_FOUND', 'message': '对话不存在。'}) from exc
    except AgentModelError as exc:
        raise HTTPException(status_code=502, detail={'code': 'MODEL_REQUEST_FAILED', 'message': str(exc)}) from exc
    except AgentError as exc:
        raise HTTPException(status_code=502, detail={'code': 'AGENT_FAILED', 'message': str(exc)}) from exc
