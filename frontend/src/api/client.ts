import axios from 'axios'
import type { CandidateDetail, CandidateSummary, ChatMessage, Citation, Health } from '../types'

const http = axios.create({ baseURL: '/api', timeout: 65000 })

export function readableError(error: unknown, fallback = '操作失败，请稍后重试。'): string {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail
    if (detail && typeof detail === 'object' && 'message' in detail) return String(detail.message)
    if (typeof detail === 'string') return detail
    if (!error.response) return '无法连接后端，请确认 FastAPI 服务已启动。'
  }
  return error instanceof Error ? error.message : fallback
}

export async function listCandidates(keyword?: string): Promise<CandidateSummary[]> {
  const response = await http.get('/candidates', { params: keyword ? { keyword } : {} })
  return response.data
}

export async function getCandidate(id: number): Promise<CandidateDetail> {
  const response = await http.get(`/candidates/${id}`)
  return response.data
}

export async function getHealth(): Promise<Health> {
  const response = await http.get('/health')
  return response.data
}

export async function uploadResume(file: File, onProgress?: (percent: number) => void): Promise<CandidateDetail> {
  const body = new FormData()
  body.append('file', file)
  try {
    const response = await http.post('/resumes', body, {
      onUploadProgress: event => onProgress?.(event.total ? Math.round(event.loaded * 100 / event.total) : 0),
    })
    return response.data
  } catch (error) {
    throw new Error(readableError(error, '简历上传失败。'))
  }
}

export function resumeFileUrl(resumeId: number): string {
  return `/api/resumes/${resumeId}/file`
}

export async function createConversation(): Promise<{ id: string }> {
  const response = await http.post('/conversations')
  return response.data
}

export async function getConversation(id: string): Promise<{ id: string; messages: ChatMessage[] }> {
  const response = await http.get(`/conversations/${id}`)
  return response.data
}

export async function sendChat(conversationId: string, message: string): Promise<{ answer: string; citations: Citation[]; conversation_id: string }> {
  try {
    const response = await http.post('/chat', { conversation_id: conversationId, message })
    return response.data
  } catch (error) {
    throw new Error(readableError(error, '问答失败，请稍后重试。'))
  }
}
