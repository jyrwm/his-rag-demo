<template>
  <main class="wrap">
    <h1>HIS 脱敏知识库问答 Demo</h1>
    <p class="hint">合成样例语料 · 仅技术演示，不构成诊疗建议</p>

    <form @submit.prevent="ask">
      <input v-model="q" placeholder="问一个 HIS 政策问题，如：门（急）诊电子病历保存多少年" />
      <button type="submit" :disabled="loading">{{ loading ? "查询中…" : "提问" }}</button>
    </form>

    <section v-if="answered">
      <div v-if="refused" class="refused">【越界拒答】本知识库只含 HIS 政策类文档，没有找到能回答该问题的依据。</div>
      <p v-else class="answer">{{ answer }}</p>

      <aside v-if="citations.length">
        <h3>来源</h3>
        <ol>
          <li v-for="c, i in citations">
            <b>[{{ i + 1 }}]</b> {{ c.source }} › {{ c.section }}
            <span class="score">score {{ c.score }}</span>
          </li>
        </ol>
      </aside>
    </section>
  </main>
</template>

<script lang="typescript">
export default {
  data() {
    return { q: "", loading: false, answered: false, refused: false, answer: "", citations: [] };
  },
  methods: {
    async ask() {
      if (!this.q.trim() || this.loading) return;
      this.loading = true;
      try {
        const res = await fetch("/api/ask", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ query: this.q, topK: 3 }),
        });
        const data = await res.json();
        this.answered = true;
        this.refused = data.refused;
        this.answer = data.answer || "";
        this.citations = data.citations || [];
      } catch (e) {
        this.answered = true; this.refused = true;
        this.answer = "API 请求失败: " + e;
      } finally { this.loading = false; }
    },
  },
};
</script>

<style>
  .wrap { max-width: 860px; margin: 24px auto; font-family: sans-serif; line-height: 1.7; }
  .hint { color: #888; font-size: 13px; }
  form { display: flex; gap: 8px; }
  input { flex: 1; padding: 8px 12px; font-size: 15px; }
  button { padding: 8px 18px; }
  .answer { background: #f6f8fa; padding: 12px 16px; border-radius: 8px; white-space: pre-wrap; }
  .refused { background: #fff3f0; color: #a33; padding: 12px 16px; border-radius: 8px; }
  .score { color: #999; font-size: 12px; }
  aside { margin-top: 12px; }
</style>
