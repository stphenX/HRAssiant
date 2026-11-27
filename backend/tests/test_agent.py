import copy
import json
from types import SimpleNamespace

import pytest

from app.models import Candidate, Message, Resume, ResumeChunk
from app.services.agent import (
    AgentError, AgentLoopError, AgentModelError, ConversationNotFoundError,
    ResumeAgent, create_conversation,
)


def tool_call(name, arguments, call_id='call_1'):
    return SimpleNamespace(
        id=call_id, type='function',
        function=SimpleNamespace(name=name, arguments=json.dumps(arguments) if not isinstance(arguments, str) else arguments),
    )


def response(*calls):
    message = SimpleNamespace(content=None, tool_calls=list(calls))
    return SimpleNamespace(choices=[SimpleNamespace(message=message)])


class FakeClient:
    def __init__(self, responses=None, error=None):
        self.responses = list(responses or [])
        self.error = error
        self.calls = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        self.calls.append(copy.deepcopy(kwargs))
        if self.error:
            raise self.error
        return self.responses.pop(0)


def seeded_candidate(db_session):
    candidate = Candidate(name='陈宇', target_role='后端工程师', skills_json='["FastAPI"]')
    candidate.resume = Resume(original_filename='陈宇.pdf', stored_path='chen.pdf', file_hash='c' * 64, file_type='pdf', raw_text='项目：FastAPI 招聘系统')
    candidate.resume.chunks.append(ResumeChunk(position=0, section='项目经历', text='项目：FastAPI 招聘系统'))
    db_session.add(candidate)
    db_session.commit()
    return candidate


def test_agent_searches_reads_and_returns_only_selected_verified_citations(db_session):
    candidate = seeded_candidate(db_session)
    conversation = create_conversation(db_session)
    chunk_id = candidate.resume.chunks[0].id
    client = FakeClient([
        response(tool_call('search_resumes', {'query': 'FastAPI'}, 'search')),
        response(tool_call('read_resume_chunks', {'chunk_ids': [chunk_id]}, 'read')),
        response(tool_call('submit_answer', {'answer': '陈宇做过 FastAPI 招聘系统。', 'source_chunk_ids': [chunk_id, 999999], 'answer_kind': 'grounded'}, 'submit')),
    ])
    result = ResumeAgent(db_session, client, 'demo').chat(conversation.id, '谁有 FastAPI 经验？')
    assert result.answer == '陈宇做过 FastAPI 招聘系统。'
    assert [citation.chunk_id for citation in result.citations] == [chunk_id]
    assert result.citations[0].candidate_id == candidate.id
    messages = db_session.query(Message).order_by(Message.id).all()
    assert [message.role for message in messages] == ['user', 'assistant']
    assert len(json.loads(messages[1].citations_json)) == 1
    assert client.calls[0]['model'] == 'demo'


def test_agent_uses_exactly_latest_eight_prior_messages(db_session):
    conversation = create_conversation(db_session)
    for index in range(10):
        conversation.messages.append(Message(role='user' if index % 2 == 0 else 'assistant', content=f'm{index}'))
    db_session.commit()
    client = FakeClient([response(tool_call('submit_answer', {'answer': '你好', 'source_chunk_ids': [], 'answer_kind': 'general'}))])
    ResumeAgent(db_session, client, 'demo').chat(conversation.id, 'new')
    contents = [message['content'] for message in client.calls[0]['messages'] if message['role'] != 'system']
    assert contents == [f'm{index}' for index in range(2, 10)] + ['new']


def test_grounded_answer_without_valid_citation_becomes_safe_response(db_session):
    conversation = create_conversation(db_session)
    client = FakeClient([response(tool_call('submit_answer', {'answer': '编造的经历', 'source_chunk_ids': [12345], 'answer_kind': 'grounded'}))])
    result = ResumeAgent(db_session, client, 'demo').chat(conversation.id, '经历')
    assert result.answer == '未找到足够的简历依据。'
    assert result.citations == []


@pytest.mark.parametrize('kind,expected', [('general', '你好，可以问我简历问题。'), ('no_information', '知识库没有这项信息。')])
def test_non_grounded_answer_does_not_require_citation(db_session, kind, expected):
    conversation = create_conversation(db_session)
    client = FakeClient([response(tool_call('submit_answer', {'answer': expected, 'source_chunk_ids': [], 'answer_kind': kind}))])
    result = ResumeAgent(db_session, client, 'demo').chat(conversation.id, '你好')
    assert result.answer == expected and result.citations == []


def test_malformed_tool_json_and_unknown_tool_are_safe_errors(db_session):
    conversation = create_conversation(db_session)
    for calls in ([response(tool_call('search_resumes', '{bad'))], [response(tool_call('delete_all', {}))]):
        client = FakeClient(calls)
        with pytest.raises(AgentError) as error:
            ResumeAgent(db_session, client, 'demo').chat(conversation.id, '查询')
        assert 'secret' not in str(error.value)


def test_unknown_conversation_is_rejected(db_session):
    with pytest.raises(ConversationNotFoundError):
        ResumeAgent(db_session, FakeClient(), 'demo').chat('missing', '查询')


def test_model_exception_does_not_leak_configuration(db_session):
    conversation = create_conversation(db_session)
    client = FakeClient(error=RuntimeError('failed with secret-key'))
    with pytest.raises(AgentModelError) as error:
        ResumeAgent(db_session, client, 'demo').chat(conversation.id, '查询')
    assert 'secret-key' not in str(error.value)


def test_agent_stops_after_five_rounds_without_submit(db_session):
    conversation = create_conversation(db_session)
    client = FakeClient([response(tool_call('search_resumes', {'query': 'FastAPI'}, f'call_{index}')) for index in range(5)])
    with pytest.raises(AgentLoopError):
        ResumeAgent(db_session, client, 'demo').chat(conversation.id, '查询')
    assert len(client.calls) == 5


