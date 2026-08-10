export interface Paper {
  id: string
  title: string
  authors: Author[]
  abstract: string
  year: number | null
  journal: string
  doi: string
  keywords: string[]
  file_name: string
  file_size: number
  page_count: number
  language: string
  parsed: number
  created_at: string
  updated_at: string
}

export interface Author {
  name: string
  affiliation?: string
}

export interface PaperListItem {
  id: string
  title: string
  authors: Author[]
  year: number | null
  journal: string
  doi: string
  file_name: string
  page_count: number
  parsed: number
  tags: Tag[]
  reading_progress?: ReadingProgress | null
  created_at: string
}

export interface ReadingProgress {
  current_page: number
  total_pages: number
  is_completed: boolean
}

export interface Tag {
  id: string
  name: string
  color: string
  description?: string
  paper_count?: number
  created_at?: string
}

export interface Annotation {
  id: string
  paper_id: string
  type: 'highlight' | 'note' | 'bookmark'
  page: number
  rect_json?: string
  content: string
  color: string
  tags: string[]
  created_at: string
  updated_at: string
}

export interface AnalysisResult {
  id: string
  paper_id: string
  type: string
  content: any
  evidence: EvidenceItem[]
  model: string
  insufficient: boolean
  error?: string
  created_at: string
  updated_at: string
}

export interface EvidenceItem {
  text: string
  page: number
  chunk_index: number
}

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  citations: CitationItem[]
  created_at: string
}

export interface CitationItem {
  paper_id: string
  paper_title?: string
  text: string
  page: number
}

export interface SearchResult {
  paper_id: string
  paper_title: string
  content: string
  field: string
  page?: number
  score: number
}

export interface Citation {
  paper_id: string
  title: string
  gb7714: string
  apa: string
  mla: string
  ieee: string
}

export interface ReadingState {
  paper_id: string
  current_page: number
  total_pages: number
  scroll_position: number
  zoom_level: number
  last_read_at?: string
  total_read_seconds: number
  is_completed: boolean
}
