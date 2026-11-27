import { mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import App from '../App.vue'
import { getCandidate, getConversation } from '../api/client'
import type { CandidateDetail } from '../types'

vi.mock('../api/client', () => ({
  listCandidates: vi.fn().mockResolvedValue([]),
  getHealth: vi.fn().mockResolvedValue({ status: 'ok', model_configured: true, resume_count: 1 }),
  getCandidate: vi.fn(),
  getConversation: vi.fn(),
  createConversation: vi.fn(),
  sendChat: vi.fn(),
  resumeFileUrl: vi.fn((id: number) => `/api/resumes/${id}/file`),
  readableError: vi.fn((error: Error) => error.message),
}))

const detail: CandidateDetail = {
  id: 1, name: '陈宇', target_role: '后端工程师', skills: ['FastAPI'], resume_id: 2, file_type: 'pdf',
  email: '', phone: '', education_summary: '', work_summary: '', project_summary: '', raw_text: '', original_filename: '陈宇.pdf',
  chunks: [{ id: 8, position: 0, section: '项目经历', text: 'FastAPI 招聘系统' }],
}

beforeEach(() => {
  window.localStorage.clear()
  vi.clearAllMocks()
  window.localStorage.setItem('agentic-resume-conversation', 'saved-id')
  vi.mocked(getConversation).mockResolvedValue({
    id: 'saved-id', messages: [{ id: 1, role: 'assistant', content: '有据回答', citations: [{ candidate_id: 1, candidate_name: '陈宇', resume_id: 2, filename: '陈宇.pdf', chunk_id: 8, section: '项目经历', text: 'FastAPI 招聘系统', position: 0 }] }],
  })
  vi.mocked(getCandidate).mockResolvedValue(detail)
})

describe('App source navigation', () => {
  it('opens the cited candidate and focuses the source chunk', async () => {
    const wrapper = mount(App)
    await vi.waitFor(() => expect(wrapper.find('[data-testid="citation-8"]').exists()).toBe(true))
    await wrapper.get('[data-testid="citation-8"]').trigger('click')
    await vi.waitFor(() => expect(getCandidate).toHaveBeenCalledWith(1))
    expect(wrapper.get('[data-chunk-id="8"]').classes()).toContain('source-focus')
  })
})


