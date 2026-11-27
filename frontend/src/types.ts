export interface CandidateSummary {
  id: number
  name: string
  target_role: string
  skills: string[]
  resume_id: number
  file_type: 'pdf' | 'docx' | string
}

export interface ResumeChunk {
  id: number
  position: number
  section: string
  text: string
}

export interface CandidateDetail extends CandidateSummary {
  email: string
  phone: string
  education_summary: string
  work_summary: string
  project_summary: string
  raw_text: string
  original_filename: string
  chunks: ResumeChunk[]
}

export interface Citation {
  candidate_id: number
  candidate_name: string
  resume_id: number
  filename: string
  chunk_id: number
  section: string
  text: string
  position: number
}

export interface ChatMessage {
  id?: number
  role: 'user' | 'assistant'
  content: string
  citations: Citation[]
}

export interface Health {
  status: string
  model_configured: boolean
  resume_count: number
}
