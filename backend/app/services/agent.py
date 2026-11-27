import json
from dataclasses import asdict
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Conversation, Message
from app.schemas import Citation
from app.services.retrieval import (
    SearchResult, get_candidate, list_candidates as query_candidates,
    read_resume_chunks, search_resumes,
)

SAFE_NO_EVIDENCE = '未找到足够的简历依据。'
SYSTEM_PROMPT = '''你是 HR 简历知识库助手。所有关于候选人的事实都必须来自工具返回的简历内容，不得凭常识补写。
主动使用检索和原文读取工具回答；信息不足时明确说明。最终必须调用 submit_answer。
grounded 用于有简历事实的回答，source_chunk_ids 只能包含支持该答案且本轮实际检索到的分块 ID。
no_information 用于知识库没有依据的情况，general 仅用于普通寒暄。使用简洁、清晰的中文。'''

TOOLS = [
    {'type': 'function', 'function': {'name': 'search_resumes', 'description': '在全部简历中检索技能、经历和原文', 'parameters': {'type': 'object', 'properties': {'query': {'type': 'string'}, 'limit': {'type': 'integer', 'default': 6, 'minimum': 1, 'maximum': 10}}, 'required': ['query']}}},
    {'type': 'function', 'function': {'name': 'list_candidates', 'description': '列出或按关键词筛选候选人', 'parameters': {'type': 'object', 'properties': {'keyword': {'type': ['string', 'null']}}}}},
    {'type': 'function', 'function': {'name': 'get_candidate', 'description': '读取候选人的结构化信息与分块目录', 'parameters': {'type': 'object', 'properties': {'candidate_id': {'type': 'integer'}}, 'required': ['candidate_id']}}},
    {'type': 'function', 'function': {'name': 'read_resume_chunks', 'description': '按分块 ID 读取简历原文', 'parameters': {'type': 'object', 'properties': {'chunk_ids': {'type': 'array', 'items': {'type': 'integer'}, 'maxItems': 10}}, 'required': ['chunk_ids']}}},
    {'type': 'function', 'function': {'name': 'submit_answer', 'description': '提交最终答案及其真实来源', 'parameters': {'type': 'object', 'properties': {'answer': {'type': 'string'}, 'source_chunk_ids': {'type': 'array', 'items': {'type': 'integer'}}, 'answer_kind': {'type': 'string', 'enum': ['grounded', 'no_information', 'general']}}, 'required': ['answer', 'source_chunk_ids', 'answer_kind']}}},
]


class AgentError(RuntimeError):
    pass


class AgentModelError(AgentError):
    pass


class AgentLoopError(AgentError):
    pass


class ConversationNotFoundError(AgentError):
    pass


class AgentResult:
    def __init__(self, answer: str, citations: list[Citation], conversation_id: str):
        self.answer = answer
        self.citations = citations
        self.conversation_id = conversation_id


def create_conversation(db: Session) -> Conversation:
    conversation = Conversation()
    db.add(conversation)
    db.commit()
    return conversation


def get_conversation_messages(db: Session, conversation_id: str) -> list[Message]:
    return list(db.scalars(select(Message).where(Message.conversation_id == conversation_id).order_by(Message.id)).all())


def _citation(source: SearchResult) -> Citation:
    return Citation(
        candidate_id=source.candidate_id, candidate_name=source.candidate_name,
        resume_id=source.resume_id, filename=source.filename, chunk_id=source.chunk_id,
        section=source.section, text=source.text, position=source.position,
    )


class ResumeAgent:
    def __init__(self, db: Session, client: Any, model: str):
        self.db = db
        self.client = client
        self.model = model

    def chat(self, conversation_id: str, user_message: str) -> AgentResult:
        conversation = self.db.get(Conversation, conversation_id)
        if not conversation:
            raise ConversationNotFoundError('对话不存在或已被删除。')
        history = get_conversation_messages(self.db, conversation_id)[-8:]
        messages = [{'role': 'system', 'content': SYSTEM_PROMPT}]
        messages.extend({'role': message.role, 'content': message.content} for message in history)
        messages.append({'role': 'user', 'content': user_message})
        available_sources: dict[int, SearchResult] = {}
        for _ in range(5):
            try:
                response = self.client.chat.completions.create(
                    model=self.model, messages=messages, tools=TOOLS, tool_choice='auto',
                )
            except Exception as exc:
                raise AgentModelError('大模型服务调用失败，请稍后重试。') from exc
            if not response.choices:
                raise AgentModelError('大模型服务返回了空响应。')
            model_message = response.choices[0].message
            calls = list(model_message.tool_calls or [])
            assistant_message = {'role': 'assistant', 'content': model_message.content or ''}
            if calls:
                assistant_message['tool_calls'] = [
                    {'id': call.id, 'type': 'function', 'function': {'name': call.function.name, 'arguments': call.function.arguments}}
                    for call in calls
                ]
            messages.append(assistant_message)
            if not calls:
                messages.append({'role': 'user', 'content': '请使用可用工具查询并通过 submit_answer 提交答案。'})
                continue
            for call in calls:
                name = call.function.name
                try:
                    arguments = json.loads(call.function.arguments or '{}')
                    if not isinstance(arguments, dict):
                        raise ValueError('arguments must be an object')
                except (json.JSONDecodeError, ValueError) as exc:
                    raise AgentError('模型返回了无法解析的工具参数。') from exc
                if name == 'submit_answer':
                    result = self._submit(conversation_id, user_message, arguments, available_sources)
                    return result
                output, sources = self._execute_tool(name, arguments)
                available_sources.update({source.chunk_id: source for source in sources})
                messages.append({'role': 'tool', 'tool_call_id': call.id, 'content': json.dumps(output, ensure_ascii=False)})
        raise AgentLoopError('模型未能在限定步骤内形成可靠回答，请换种方式提问。')

    def _execute_tool(self, name: str, arguments: dict) -> tuple[Any, list[SearchResult]]:
        try:
            if name == 'search_resumes':
                results = search_resumes(self.db, str(arguments['query']), int(arguments.get('limit', 6)))
                return [asdict(result) for result in results], results
            if name == 'list_candidates':
                candidates = query_candidates(self.db, arguments.get('keyword'))
                return [{'candidate_id': c.id, 'name': c.name, 'target_role': c.target_role, 'skills': json.loads(c.skills_json or '[]'), 'resume_id': c.resume.id} for c in candidates], []
            if name == 'get_candidate':
                candidate = get_candidate(self.db, int(arguments['candidate_id']))
                if not candidate:
                    return {'error': '候选人不存在'}, []
                return {
                    'candidate_id': candidate.id, 'name': candidate.name, 'target_role': candidate.target_role,
                    'email': candidate.email, 'phone': candidate.phone, 'education_summary': candidate.education_summary,
                    'skills': json.loads(candidate.skills_json or '[]'), 'work_summary': candidate.work_summary,
                    'project_summary': candidate.project_summary, 'resume_id': candidate.resume.id,
                    'chunks': [{'chunk_id': chunk.id, 'section': chunk.section, 'position': chunk.position} for chunk in candidate.resume.chunks],
                }, []
            if name == 'read_resume_chunks':
                chunk_ids = arguments['chunk_ids']
                if not isinstance(chunk_ids, list):
                    raise ValueError('chunk_ids must be a list')
                results = read_resume_chunks(self.db, chunk_ids)
                return [asdict(result) for result in results], results
            raise AgentError('模型请求了不支持的工具。')
        except AgentError:
            raise
        except Exception as exc:
            raise AgentError('模型工具参数不正确或检索失败。') from exc

    def _submit(self, conversation_id: str, user_message: str, arguments: dict, available: dict[int, SearchResult]) -> AgentResult:
        answer = arguments.get('answer')
        kind = arguments.get('answer_kind')
        source_ids = arguments.get('source_chunk_ids')
        if not isinstance(answer, str) or not answer.strip() or kind not in {'grounded', 'no_information', 'general'} or not isinstance(source_ids, list):
            raise AgentError('模型提交的答案格式不正确。')
        valid_ids = [chunk_id for chunk_id in source_ids if isinstance(chunk_id, int) and chunk_id in available][:10]
        sources = read_resume_chunks(self.db, valid_ids)
        citations = [_citation(source) for source in sources]
        final_answer = answer.strip()
        if kind == 'grounded' and not citations:
            final_answer = SAFE_NO_EVIDENCE
        result = AgentResult(final_answer, citations, conversation_id)
        try:
            self.db.add(Message(conversation_id=conversation_id, role='user', content=user_message))
            self.db.add(Message(
                conversation_id=conversation_id, role='assistant', content=final_answer,
                citations_json=json.dumps([citation.model_dump() for citation in citations], ensure_ascii=False),
            ))
            self.db.commit()
        except Exception as exc:
            self.db.rollback()
            raise AgentError('对话保存失败，请稍后重试。') from exc
        return result
