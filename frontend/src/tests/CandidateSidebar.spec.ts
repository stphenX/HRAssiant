import { mount } from '@vue/test-utils'
import { describe, expect, it, vi, beforeEach } from 'vitest'
import CandidateSidebar from '../components/CandidateSidebar.vue'
import UploadDialog from '../components/UploadDialog.vue'
import { uploadResume } from '../api/client'
import type { CandidateSummary } from '../types'

vi.mock('../api/client', () => ({ uploadResume: vi.fn() }))

const candidate: CandidateSummary = {
  id: 1, name: '陈宇', target_role: '后端工程师', skills: ['Python', 'FastAPI'], resume_id: 2, file_type: 'pdf',
}

beforeEach(() => vi.clearAllMocks())

async function chooseFile(wrapper: ReturnType<typeof mount>, file: File) {
  const input = wrapper.get('[data-testid="file-input"]')
  Object.defineProperty(input.element, 'files', { value: [file], configurable: true })
  await input.trigger('change')
}

describe('CandidateSidebar', () => {
  it('shows loading empty and error states', async () => {
    const wrapper = mount(CandidateSidebar, { props: { candidates: [], loading: true } })
    expect(wrapper.text()).toContain('正在读取候选人')
    await wrapper.setProps({ loading: false })
    expect(wrapper.text()).toContain('还没有候选人')
    await wrapper.setProps({ error: '后端不可用' })
    expect(wrapper.text()).toContain('后端不可用')
  })

  it('emits search selection and upload actions', async () => {
    const wrapper = mount(CandidateSidebar, { props: { candidates: [candidate] } })
    await wrapper.get('input[type="search"]').setValue('FastAPI')
    expect(wrapper.emitted('search')?.[0]).toEqual(['FastAPI'])
    await wrapper.get('[data-testid="candidate-1"]').trigger('click')
    expect(wrapper.emitted('select')?.[0]).toEqual([1])
    await wrapper.get('[data-testid="open-upload"]').trigger('click')
    expect(wrapper.emitted('upload')).toHaveLength(1)
  })
})

describe('UploadDialog', () => {
  it('accepts PDF and DOCX, reports progress and emits uploaded candidate', async () => {
    vi.mocked(uploadResume).mockImplementation(async (_file, onProgress) => {
      onProgress?.(45)
      return { ...candidate, email: '', phone: '', education_summary: '', work_summary: '', project_summary: '', raw_text: '', original_filename: 'new.pdf', chunks: [] }
    })
    const wrapper = mount(UploadDialog)
    expect(wrapper.get('input[type="file"]').attributes('accept')).toBe('.pdf,.docx')
    const file = new File(['resume'], 'new.pdf', { type: 'application/pdf' })
    await chooseFile(wrapper, file)
    await wrapper.get('[data-testid="submit-upload"]').trigger('click')
    await vi.waitFor(() => expect(wrapper.emitted('uploaded')).toHaveLength(1))
    expect(uploadResume).toHaveBeenCalled()
  })

  it('shows a readable API error and keeps the dialog open', async () => {
    vi.mocked(uploadResume).mockRejectedValue(new Error('这份简历已经存在'))
    const wrapper = mount(UploadDialog)
    await chooseFile(wrapper, new File(['same'], 'same.docx'))
    await wrapper.get('[data-testid="submit-upload"]').trigger('click')
    await vi.waitFor(() => expect(wrapper.text()).toContain('这份简历已经存在'))
    expect(wrapper.emitted('close')).toBeUndefined()
  })
})

