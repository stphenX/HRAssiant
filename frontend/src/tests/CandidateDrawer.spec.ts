import { mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import CandidateDrawer from '../components/CandidateDrawer.vue'
import { getCandidate, resumeFileUrl } from '../api/client'
import type { CandidateDetail } from '../types'

vi.mock('../api/client', () => ({
  getCandidate: vi.fn(),
  resumeFileUrl: vi.fn((id: number) => `/api/resumes/${id}/file`),
}))

const detail: CandidateDetail = {
  id: 1, name: '陈宇', target_role: '后端工程师', skills: ['FastAPI'], resume_id: 2, file_type: 'pdf',
  email: 'chenyu@example.com', phone: '13800000002', education_summary: '某大学 本科', work_summary: '后端开发',
  project_summary: 'FastAPI 招聘系统', raw_text: '姓名：陈宇', original_filename: '陈宇.pdf',
  chunks: [{ id: 8, position: 0, section: '项目经历', text: 'FastAPI 招聘系统' }],
}

beforeEach(() => {
  vi.clearAllMocks()
  vi.mocked(getCandidate).mockResolvedValue(detail)
})

describe('CandidateDrawer', () => {
  it('shows structured facts, PDF preview and focused citation text', async () => {
    const wrapper = mount(CandidateDrawer, { props: { candidateId: 1, focusChunkId: 8 } })
    await vi.waitFor(() => expect(wrapper.text()).toContain('FastAPI 招聘系统'))
    expect(wrapper.text()).toContain('chenyu@example.com')
    expect(wrapper.get('iframe').attributes('src')).toBe('/api/resumes/2/file')
    expect(wrapper.get('[data-chunk-id="8"]').classes()).toContain('source-focus')
    expect(resumeFileUrl).toHaveBeenCalledWith(2)
  })

  it('shows parsed text and download for DOCX instead of an iframe', async () => {
    vi.mocked(getCandidate).mockResolvedValue({ ...detail, file_type: 'docx', original_filename: '陈宇.docx' })
    const wrapper = mount(CandidateDrawer, { props: { candidateId: 1 } })
    await vi.waitFor(() => expect(wrapper.text()).toContain('姓名：陈宇'))
    expect(wrapper.find('iframe').exists()).toBe(false)
    expect(wrapper.get('[data-testid="download-resume"]').attributes('href')).toBe('/api/resumes/2/file')
  })
})
