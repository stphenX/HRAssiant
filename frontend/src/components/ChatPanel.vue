<script setup lang="ts">
import { nextTick, onMounted, ref } from 'vue'
import { createConversation, getConversation, readableError, sendChat } from '../api/client'
import CitationList from './CitationList.vue'
import type { ChatMessage, Citation } from '../types'

const props = withDefaults(defineProps<{ modelConfigured?: boolean }>(), { modelConfigured: true })
const emit = defineEmits<{ selectSource: [citation: Citation]; newConversation: [] }>()
const STORAGE_KEY = 'agentic-resume-conversation'
const conversationId = ref<string | null>(window.localStorage.getItem(STORAGE_KEY))
const messages = ref<ChatMessage[]>([])
const input = ref('')
const pending = ref(false)
const restoring = ref(false)
const error = ref('')
const messageList = ref<HTMLElement | null>(null)
const examples = ['谁有 FastAPI 项目经验？', '介绍一下陈宇的教育背景', '哪些候选人做过前端项目？']

async function scrollToBottom() {
  await nextTick()
  const element = messageList.value
  if (element && typeof element.scrollTo === 'function') element.scrollTo({ top: element.scrollHeight, behavior: 'smooth' })
}

async function restore() {
  if (!conversationId.value) return
  restoring.value = true
  try {
    const history = await getConversation(conversationId.value)
    messages.value = history.messages
    await scrollToBottom()
  } catch {
    conversationId.value = null
    messages.value = []
    window.localStorage.removeItem(STORAGE_KEY)
  } finally {
    restoring.value = false
  }
}

async function send(text?: string) {
  const content = (text ?? input.value).trim()
  if (!content || pending.value || restoring.value) return
  pending.value = true
  error.value = ''
  try {
    if (!conversationId.value) {
      const created = await createConversation()
      conversationId.value = created.id
      window.localStorage.setItem(STORAGE_KEY, created.id)
    }
    messages.value.push({ role: 'user', content, citations: [] })
    input.value = ''
    await scrollToBottom()
    const result = await sendChat(conversationId.value, content)
    messages.value.push({ role: 'assistant', content: result.answer, citations: result.citations })
    await scrollToBottom()
  } catch (reason) {
    const lastMessage = messages.value[messages.value.length - 1]
    if (lastMessage?.role === 'user' && lastMessage.content === content) messages.value.pop()
    input.value = content
    error.value = readableError(reason, '问答失败，请稍后重试。')
  } finally {
    pending.value = false
  }
}

function reset() {
  conversationId.value = null
  messages.value = []
  input.value = ''
  error.value = ''
  pending.value = false
  window.localStorage.removeItem(STORAGE_KEY)
  emit('newConversation')
}

onMounted(restore)
defineExpose({ reset })
</script>

<template>
  <section class="chat-panel">
    <header class="chat-header">
      <div><span class="agent-dot" /><span><strong>简历问答助手</strong><small>{{ props.modelConfigured ? 'Agent 在线 · 回答附原文依据' : '模型未配置 · 简历管理仍可使用' }}</small></span></div>
      <button data-testid="new-chat" type="button" class="text-button" @click="reset">清空对话</button>
    </header>
    <div ref="messageList" class="message-list" aria-live="polite">
      <div v-if="!messages.length" class="chat-welcome">
        <div class="welcome-symbol">✦</div>
        <span class="eyebrow">RESUME INTELLIGENCE</span>
        <h1>每一份经历，都有据可查</h1>
        <p>直接提问，Agent 会检索简历并整理答案。<br>不再需要在文件之间来回寻找。</p>
        <div class="example-prompts">
          <button v-for="example in examples" :key="example" type="button" @click="send(example)"><span>↗</span>{{ example }}</button>
        </div>
      </div>
      <template v-else>
        <article v-for="(message, index) in messages" :key="message.id ?? index" class="message" :class="message.role">
          <span class="message-avatar">{{ message.role === 'user' ? 'HR' : '✦' }}</span>
          <div class="message-body">
            <span class="message-author">{{ message.role === 'user' ? '你' : '简历助手' }}</span>
            <div class="message-bubble">{{ message.content }}</div>
            <CitationList v-if="message.role === 'assistant'" :citations="message.citations" @select="emit('selectSource', $event)" />
          </div>
        </article>
      </template>
      <div v-if="pending" class="message assistant"><span class="message-avatar">✦</span><div class="message-body"><span class="message-author">简历助手</span><div class="message-bubble thinking"><i /><i /><i />正在检索并核对原文</div></div></div>
    </div>
    <div class="composer-wrap">
      <p v-if="error" class="chat-error" role="alert">{{ error }} <button type="button" @click="send()">重试</button></p>
      <div class="composer" :class="{ disabled: pending }">
        <textarea v-model="input" rows="2" maxlength="4000" placeholder="询问候选人的技能、经历或项目…" aria-label="向简历知识库提问" @keydown.enter.exact.prevent="send()" />
        <button data-testid="send-message" class="send-button" type="button" aria-label="发送" :disabled="pending || restoring" @click="send()">↑</button>
      </div>
      <span class="composer-hint">Enter 发送 · Shift + Enter 换行 · 回答仅依据知识库简历</span>
    </div>
  </section>
</template>


