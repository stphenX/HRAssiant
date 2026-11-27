import { mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import ChatPanel from '../components/ChatPanel.vue'
import { createConversation, getConversation, sendChat } from '../api/client'
import type { Citation } from '../types'

vi.mock('../api/client', () => ({
  createConversation: vi.fn(),
  getConversation: vi.fn(),
  sendChat: vi.fn(),
  readableError: vi.fn((error: Error) => error.message),
}))

const citation: Citation = {
  candidate_id: 1, candidate_name: '陈宇', resume_id: 2, filename: '陈宇.pdf', chunk_id: 8,
  section: '项目经历', text: 'FastAPI 招聘系统', position: 0,
}

beforeEach(() => {
  window.localStorage.clear()
  vi.clearAllMocks()
  vi.mocked(createConversation).mockResolvedValue({ id: 'new-conversation' })
  vi.mocked(sendChat).mockResolvedValue({ answer: '陈宇有 FastAPI 经验。', citations: [citation], conversation_id: 'new-conversation' })
})

describe('ChatPanel', () => {
  it('shows examples and prevents blank submission', async () => {
    const wrapper = mount(ChatPanel)
    expect(wrapper.text()).toContain('谁有 FastAPI 项目经验')
    await wrapper.get('textarea').setValue('   ')
    await wrapper.get('[data-testid="send-message"]').trigger('click')
    expect(createConversation).not.toHaveBeenCalled()
    expect(sendChat).not.toHaveBeenCalled()
  })

  it('creates the first conversation and renders response citations', async () => {
    const wrapper = mount(ChatPanel)
    await wrapper.get('textarea').setValue('介绍陈宇的项目')
    await wrapper.get('[data-testid="send-message"]').trigger('click')
    await vi.waitFor(() => expect(wrapper.text()).toContain('陈宇有 FastAPI 经验。'))
    expect(createConversation).toHaveBeenCalledOnce()
    expect(sendChat).toHaveBeenCalledWith('new-conversation', '介绍陈宇的项目')
    expect(wrapper.text()).toContain('陈宇.pdf')
    expect(wrapper.text()).toContain('FastAPI 招聘系统')
    await wrapper.get('[data-testid="citation-8"]').trigger('click')
    expect(wrapper.emitted('selectSource')?.[0]).toEqual([citation])
    expect(window.localStorage.getItem('agentic-resume-conversation')).toBe('new-conversation')
  })

  it('restores history and reuses the conversation for follow-ups', async () => {
    window.localStorage.setItem('agentic-resume-conversation', 'saved-id')
    vi.mocked(getConversation).mockResolvedValue({ id: 'saved-id', messages: [{ id: 1, role: 'assistant', content: '历史回答', citations: [] }] })
    const wrapper = mount(ChatPanel)
    await vi.waitFor(() => expect(wrapper.text()).toContain('历史回答'))
    await wrapper.get('textarea').setValue('他的教育背景呢')
    await wrapper.get('[data-testid="send-message"]').trigger('click')
    await vi.waitFor(() => expect(sendChat).toHaveBeenCalledWith('saved-id', '他的教育背景呢'))
    expect(createConversation).not.toHaveBeenCalled()
  })

  it('resets messages and storage for a new conversation', async () => {
    window.localStorage.setItem('agentic-resume-conversation', 'saved-id')
    vi.mocked(getConversation).mockResolvedValue({ id: 'saved-id', messages: [{ id: 1, role: 'assistant', content: '历史回答', citations: [] }] })
    const wrapper = mount(ChatPanel)
    await vi.waitFor(() => expect(wrapper.text()).toContain('历史回答'))
    await wrapper.get('[data-testid="new-chat"]').trigger('click')
    expect(wrapper.text()).not.toContain('历史回答')
    expect(window.localStorage.getItem('agentic-resume-conversation')).toBeNull()
    expect(wrapper.emitted('newConversation')).toHaveLength(1)
  })

  it('preserves retry text and shows model errors', async () => {
    vi.mocked(sendChat).mockRejectedValue(new Error('大模型服务暂时不可用'))
    const wrapper = mount(ChatPanel)
    await wrapper.get('textarea').setValue('查询项目经验')
    await wrapper.get('[data-testid="send-message"]').trigger('click')
    await vi.waitFor(() => expect(wrapper.text()).toContain('大模型服务暂时不可用'))
    expect((wrapper.get('textarea').element as HTMLTextAreaElement).value).toBe('查询项目经验')
  })
})

