<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { getHealth, listCandidates, readableError } from './api/client'
import CandidateDrawer from './components/CandidateDrawer.vue'
import ChatPanel from './components/ChatPanel.vue'
import CandidateSidebar from './components/CandidateSidebar.vue'
import UploadDialog from './components/UploadDialog.vue'
import type { CandidateDetail, CandidateSummary, Citation } from './types'

const candidates = ref<CandidateSummary[]>([])
const loading = ref(true)
const error = ref('')
const resumeCount = ref(0)
const modelConfigured = ref(false)
const chatPanel = ref<InstanceType<typeof ChatPanel> | null>(null)
const uploadOpen = ref(false)
const selectedCandidateId = ref<number | null>(null)
const focusChunkId = ref<number | null>(null)

async function loadCandidates(keyword = '') {
  loading.value = true
  error.value = ''
  try {
    candidates.value = await listCandidates(keyword || undefined)
    const health = await getHealth()
    resumeCount.value = health.resume_count
    modelConfigured.value = health.model_configured
  } catch (reason) {
    error.value = readableError(reason, '候选人读取失败。')
  } finally {
    loading.value = false
  }
}

function selectCandidate(id: number) {
  selectedCandidateId.value = id
  focusChunkId.value = null
}

function selectSource(citation: Citation) {
  selectedCandidateId.value = citation.candidate_id
  focusChunkId.value = citation.chunk_id
}

function resetChat() {
  chatPanel.value?.reset()
}

async function uploaded(_candidate: CandidateDetail) {
  await loadCandidates()
}

onMounted(() => loadCandidates())
</script>

<template>
  <div class="app-shell">
    <header class="topbar">
      <a class="brand" href="/"><span class="brand-mark">R</span><span><strong>Agentic Resume</strong><small>HR 智能简历知识库</small></span></a>
      <div class="topbar-right"><span class="knowledge-status"><i />知识库已连接 <strong>{{ resumeCount }}</strong> 份简历</span><button class="button secondary" type="button" @click="resetChat">＋ 新建对话</button></div>
    </header>
    <main class="workspace">
      <CandidateSidebar :candidates="candidates" :loading="loading" :error="error" :selected-id="selectedCandidateId" @search="loadCandidates" @select="selectCandidate" @upload="uploadOpen = true" />
      <ChatPanel ref="chatPanel" :model-configured="modelConfigured" @select-source="selectSource" />
    </main>
    <UploadDialog v-if="uploadOpen" @close="uploadOpen = false" @uploaded="uploaded" />
    <CandidateDrawer v-if="selectedCandidateId" :candidate-id="selectedCandidateId" :focus-chunk-id="focusChunkId" @close="selectedCandidateId = null" />
  </div>
</template>

