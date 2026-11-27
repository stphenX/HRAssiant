<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'
import { getCandidate, readableError, resumeFileUrl } from '../api/client'
import type { CandidateDetail } from '../types'

const props = defineProps<{ candidateId: number; focusChunkId?: number | null }>()
const emit = defineEmits<{ close: [] }>()
const detail = ref<CandidateDetail | null>(null)
const loading = ref(true)
const error = ref('')
let requestSequence = 0

async function load() {
  const sequence = ++requestSequence
  loading.value = true
  error.value = ''
  try {
    const result = await getCandidate(props.candidateId)
    if (sequence !== requestSequence) return
    detail.value = result
    await nextTick()
    if (props.focusChunkId) {
      const element = document.querySelector(`[data-chunk-id="${props.focusChunkId}"]`)
      if (element && typeof element.scrollIntoView === 'function') element.scrollIntoView({ behavior: 'smooth', block: 'center' })
    }
  } catch (reason) {
    if (sequence === requestSequence) error.value = readableError(reason, '候选人详情读取失败。')
  } finally {
    if (sequence === requestSequence) loading.value = false
  }
}
watch(() => [props.candidateId, props.focusChunkId], load, { immediate: true })
</script>

<template>
  <div class="drawer-backdrop" @click.self="emit('close')">
    <aside class="candidate-drawer" aria-label="候选人详情" @keydown.esc="emit('close')">
      <button class="dialog-close" type="button" aria-label="关闭详情" @click="emit('close')">×</button>
      <div v-if="loading" class="drawer-state"><span class="spinner" />正在读取简历…</div>
      <div v-else-if="error" class="drawer-state error-state">{{ error }}</div>
      <template v-else-if="detail">
        <header class="drawer-header">
          <span class="avatar large">{{ detail.name.slice(0, 1) }}</span>
          <div><span class="eyebrow">CANDIDATE PROFILE</span><h2>{{ detail.name }}</h2><p>{{ detail.target_role || '岗位未提取' }}</p></div>
        </header>
        <div class="contact-row"><span>{{ detail.email || '邮箱未提取' }}</span><span>{{ detail.phone || '电话未提取' }}</span></div>
        <div class="drawer-actions">
          <a class="button secondary" data-testid="download-resume" :href="resumeFileUrl(detail.resume_id)" :download="detail.original_filename">下载原简历</a>
          <span class="file-type-label">{{ detail.original_filename }}</span>
        </div>
        <section class="profile-section"><h3>专业技能</h3><div class="profile-skills"><span v-for="skill in detail.skills" :key="skill">{{ skill }}</span><i v-if="!detail.skills.length">未提取</i></div></section>
        <section class="profile-section"><h3>教育经历</h3><p>{{ detail.education_summary || '未提取' }}</p></section>
        <section class="profile-section"><h3>工作经历</h3><p>{{ detail.work_summary || '未提取' }}</p></section>
        <section class="profile-section"><h3>项目经历</h3><p>{{ detail.project_summary || '未提取' }}</p></section>
        <section class="profile-section source-section">
          <h3>简历原文与引用</h3>
          <article v-for="chunk in detail.chunks" :key="chunk.id" :data-chunk-id="chunk.id" :class="{ 'source-focus': focusChunkId === chunk.id }">
            <span>{{ chunk.section || '基本信息' }} · #{{ chunk.id }}</span>
            <p>{{ chunk.text }}</p>
          </article>
        </section>
        <section v-if="detail.file_type === 'docx'" class="profile-section"><h3>完整解析文本</h3><pre>{{ detail.raw_text }}</pre></section>
        <section v-else class="profile-section pdf-section"><h3>原文件预览</h3><iframe :src="resumeFileUrl(detail.resume_id)" :title="`${detail.name}的 PDF 简历`" /></section>
      </template>
    </aside>
  </div>
</template>
