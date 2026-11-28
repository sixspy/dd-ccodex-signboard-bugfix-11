window.SB_VIEWS = window.SB_VIEWS || {};
window.SB_VIEWS["layouts-view"] = {
  template: `
  <div class="panel">
    <h2>屏幕布局</h2>
    <p class="lead">多区画布槽位，发布时可绑定。至少一槽才可建、才可绑；零槽布局判为不可用。</p>
    <div class="row-form">
      <input v-model="form.code" placeholder="编码（小写字母开头）" />
      <input v-model="form.title" placeholder="标题" />
      <select v-model.number="form.slot_count">
        <option :value="0">零槽（应被拒绝）</option>
        <option :value="1">单槽</option>
        <option :value="2">双槽</option>
      </select>
      <button class="primary" @click="create">新建布局</button>
    </div>
    <p class="err" v-if="error">{{ error }}</p>
    <p v-if="msg">{{ msg }}</p>
    <table>
      <thead><tr><th>编码</th><th>标题</th><th>槽位数</th><th>可用</th><th>备注</th></tr></thead>
      <tbody>
        <tr v-for="l in items" :key="l.id">
          <td>{{ l.code }}</td><td>{{ l.title }}</td>
          <td>{{ l.slot_count }}</td>
          <td><span class="badge" :class="l.usable ? '' : 'bad'">{{ l.usable ? "可用" : "空槽不可用" }}</span></td>
          <td>{{ l.note || "—" }}</td>
        </tr>
      </tbody>
    </table>
  </div>`,
  data() {
    return {
      items: [], error: "", msg: "",
      form: { code: "", title: "", slot_count: 1 },
    };
  },
  mounted() { this.reload(); },
  methods: {
    async reload() { this.items = (await SB.api("/api/layouts")).items; },
    slotsFor(n) {
      const names = ["main", "ticker", "side"];
      return Array.from({ length: n }, (_, i) => ({
        name: names[i] || ("slot" + i), x: 0, y: i * 20, w: 100, h: n > 1 ? 50 : 100,
      }));
    },
    async create() {
      this.error = ""; this.msg = "";
      const slots = this.slotsFor(this.form.slot_count);
      try {
        const r = await SB.api("/api/layouts", {
          method: "POST",
          body: JSON.stringify({ code: this.form.code, title: this.form.title, slots }),
        });
        this.msg = "布局已创建 slot_count=" + r.slot_count;
        await this.reload();
      } catch (e) { this.error = e.message; }
    }
  }
};
