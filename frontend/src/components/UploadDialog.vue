<script setup lang="ts">
import { ref } from 'vue'
import { uploadResume } from '../api/client'
import type { CandidateDetail } from '../types'

const emit = defineEmits<{ close: []; uploaded: [candidate: CandidateDetail] }>()
const selectedFile = ref<File | null>(null)
const progress = ref(0)
const uploading = ref(false)
const error = ref('')

function chooseFile(event: Event) {
  const file = (event.target as HTMLInputElement).files?.[0] || null
  error.value = ''
  if (file && !/\.(pdf|docx)$/i.test(file.name)) {
    error.value = '请选择 PDF 或 DOCX 文件。'
    selectedFile.value = null
    return
  }
  if (file && file.size > 10 * 1024 * 1024) {
    error.value = '单个简历文件不能超过 10 MB。'
    selectedFile.value = null
    return
  }
  selectedFile.value = file
}

async function submit() {
  if (!selectedFile.value || uploading.value) {
    if (!selectedFile.value) error.value = '请先选择一份简历。'
    return
  }
  uploading.value = true
  error.value = ''
  progress.value = 0
  try {
    const candidate = await uploadResume(selectedFile.value, value => { progress.value = value })
    emit('uploaded', candidate)
    emit('close')
  } catch (reason) {
    error.value = reason instanceof Error ? reason.message : '上传失败，请重试。'
  } finally {
    uploading.value = false
  }
}
</script>

<template>
  <div class="modal-backdrop" @click.self="emit('close')">
    <section class="upload-dialog" role="dialog" aria-modal="true" aria-labelledby="upload-title" @keydown.esc="emit('close')">
      <button class="dialog-close" type="button" aria-label="关闭" @click="emit('close')">×</button>
      <span class="eyebrow">ADD TO KNOWLEDGE BASE</span>
      <h2 id="upload-title">上传新简历</h2>
      <p>解析文本后，HR 就可以通过对话查询这份简历。</p>
      <label class="drop-zone" :class="{ 'has-file': selectedFile }">
        <span class="drop-icon">⇧</span>
        <strong>{{ selectedFile ? selectedFile.name : '选择 PDF 或 Word 简历' }}</strong>
        <span>{{ selectedFile ? `${(selectedFile.size / 1024).toFixed(1)} KB` : '支持 .pdf / .docx，最大 10 MB' }}</span>
        <input data-testid="file-input" type="file" accept=".pdf,.docx" @change="chooseFile" />
      </label>
      <div v-if="uploading" class="upload-progress">
        <progress :value="progress" max="100" />
        <span>正在上传并解析… {{ progress }}%</span>
      </div>
      <p v-if="error" class="form-error" role="alert">{{ error }}</p>
      <div class="dialog-actions">
        <button class="button secondary" type="button" @click="emit('close')">取消</button>
        <button class="button primary" data-testid="submit-upload" type="button" :disabled="uploading" @click="submit">
          {{ uploading ? '正在入库…' : '上传并解析' }}
        </button>
      </div>
    </section>
  </div>
</template>
