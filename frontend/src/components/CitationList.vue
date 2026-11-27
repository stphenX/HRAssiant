<script setup lang="ts">
import type { Citation } from '../types'

defineProps<{ citations: Citation[] }>()
const emit = defineEmits<{ select: [citation: Citation] }>()
</script>

<template>
  <div v-if="citations.length" class="citation-list">
    <span class="citation-label">依据 {{ citations.length }} 条简历原文</span>
    <button v-for="citation in citations" :key="citation.chunk_id" type="button" class="citation-card" :data-testid="`citation-${citation.chunk_id}`" @click="emit('select', citation)">
      <span class="citation-top"><strong>{{ citation.candidate_name }}</strong><i>{{ citation.section || '简历原文' }}</i><b>↗</b></span>
      <span class="citation-text">{{ citation.text }}</span>
      <span class="citation-file">{{ citation.filename }} · 原文 #{{ citation.chunk_id }}</span>
    </button>
  </div>
</template>
