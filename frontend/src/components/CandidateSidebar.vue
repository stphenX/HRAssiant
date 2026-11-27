<script setup lang="ts">
import type { CandidateSummary } from '../types'

withDefaults(defineProps<{
  candidates: CandidateSummary[]
  loading?: boolean
  error?: string
  selectedId?: number | null
}>(), { loading: false, error: '', selectedId: null })

const emit = defineEmits<{
  search: [keyword: string]
  select: [candidateId: number]
  upload: []
}>()
</script>

<template>
  <aside class="candidate-sidebar">
    <div class="sidebar-heading">
      <div>
        <span class="eyebrow">TALENT LIBRARY</span>
        <h2>候选人</h2>
      </div>
      <button class="icon-button upload-button" data-testid="open-upload" type="button" title="上传简历" aria-label="上传简历" @click="emit('upload')">＋</button>
    </div>
    <label class="search-box">
      <span aria-hidden="true">⌕</span>
      <input type="search" placeholder="搜索姓名、岗位或技能" aria-label="搜索候选人" @input="emit('search', ($event.target as HTMLInputElement).value)" />
    </label>
    <div v-if="loading" class="sidebar-state"><span class="spinner" />正在读取候选人…</div>
    <div v-else-if="error" class="sidebar-state error-state">{{ error }}</div>
    <div v-else-if="!candidates.length" class="sidebar-state">
      <div class="empty-icon">◇</div>
      <strong>还没有候选人</strong>
      <span>上传简历，或先初始化示例数据</span>
    </div>
    <div v-else class="candidate-list">
      <button
        v-for="candidate in candidates"
        :key="candidate.id"
        type="button"
        class="candidate-card"
        :class="{ selected: selectedId === candidate.id }"
        :data-testid="`candidate-${candidate.id}`"
        @click="emit('select', candidate.id)"
      >
        <span class="avatar">{{ candidate.name.slice(0, 1) }}</span>
        <span class="candidate-copy">
          <strong>{{ candidate.name }}</strong>
          <span>{{ candidate.target_role || '岗位未提取' }}</span>
          <span class="skill-row"><i v-for="skill in candidate.skills.slice(0, 3)" :key="skill">{{ skill }}</i></span>
        </span>
        <span class="file-badge">{{ candidate.file_type }}</span>
      </button>
    </div>
    <div class="sidebar-footnote"><span class="privacy-dot" />简历仅保存在本地知识库</div>
  </aside>
</template>
