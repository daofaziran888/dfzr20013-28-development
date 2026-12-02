<template>
  <section class="page" data-module="opening-readiness">
    <header class="page-head">
      <div>
        <h2>开场准备凭据</h2>
        <p class="page-desc">
          妆发临时缺勤且无人补位时，凭据把妆发造型与仪式流程交接起来：
          总控凭凭据检查现有准备能否安全开场，实际开场或改排请求会关联回仪式流程。
        </p>
      </div>
      <div class="page-actions">
        <button class="btn primary" data-testid="open-create" type="button" @click="openCreate">
          登记开场准备凭据
        </button>
      </div>
    </header>

    <div class="stat-row">
      <article class="stat-card">
        <span class="stat-label">凭据总数</span>
        <strong class="stat-value">{{ rows.length }}</strong>
      </article>
      <article class="stat-card">
        <span class="stat-label">入场位已核销</span>
        <strong class="stat-value">{{ rows.filter((r) => r.slot_used).length }}</strong>
      </article>
      <article class="stat-card">
        <span class="stat-label">进行中缺勤</span>
        <strong class="stat-value">{{ rows.filter((r) => r.absences.some((a) => a.active)).length }}</strong>
      </article>
      <article class="stat-card">
        <span class="stat-label">异常凭据</span>
        <strong class="stat-value">{{ rows.filter((r) => r.abnormal).length }}</strong>
      </article>
    </div>

    <div class="table-scroll">
      <table class="data-table">
        <thead>
          <tr>
            <th>凭据编号</th><th>场次名称</th><th>入场位</th><th>关联环节</th>
            <th>当前生效版本</th><th>入场位状态</th><th>环节状态</th><th>凭据状态</th><th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in rows" :key="String(row.id)" :data-testid="`row-${row.id}`">
            <td>{{ row.登记编号 }}</td>
            <td>{{ row.场次名称 }}</td>
            <td>{{ row.入场位 }}</td>
            <td>#{{ row.关联环节 }}</td>
            <td>{{ row.effective_variant ?? '—' }}</td>
            <td>
              <span :class="['badge', row.slot_used ? 'badge-danger' : 'badge-ok']">
                {{ row.slot_used ? '已占用' : '可用' }}
              </span>
            </td>
            <td>{{ row.ceremony_link.state }}</td>
            <td>{{ row.status }}</td>
            <td class="row-actions">
              <button class="link" type="button" :data-testid="`open-detail-${row.id}`" @click="openDetail(row.id)">
                查看凭据/办理
              </button>
            </td>
          </tr>
          <tr v-if="!rows.length">
            <td colspan="9" class="empty-state">暂无开场准备凭据，可先登记并关联仪式环节与造型方案</td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- 登记凭据 -->
    <div v-if="showCreate" class="modal-backdrop" data-testid="create-modal">
      <form class="modal" @submit.prevent="submitCreate">
        <h3>登记开场准备凭据</h3>
        <label class="create-field"><span>场次名称</span><input v-model="createForm.场次名称" data-testid="create-场次名称" required /></label>
        <label class="create-field"><span>入场位（同一位只能实际开场一次）</span><input v-model="createForm.入场位" data-testid="create-入场位" required /></label>
        <label class="create-field"><span>关联仪式流程环节编号</span><input v-model.number="createForm.关联环节" data-testid="create-关联环节" type="number" required /></label>
        <label class="create-field"><span>关联妆发造型方案编号</span><input v-model.number="createForm.关联造型" data-testid="create-关联造型" type="number" required /></label>
        <label class="create-field"><span>总控</span><input v-model="createForm.总控" data-testid="create-总控" required /></label>
        <div class="page-actions">
          <button class="btn" type="button" @click="showCreate = false">取消</button>
          <button class="btn primary" data-testid="submit-create" type="submit" :disabled="busy">确认登记</button>
        </div>
      </form>
    </div>

    <!-- 凭据详情与办理 -->
    <div v-if="detail" class="modal-backdrop" data-testid="detail-modal">
      <div class="modal modal-wide">
        <div class="detail-head">
          <h3>{{ detail.登记编号 }} · {{ detail.场次名称 }}</h3>
          <button class="btn" type="button" @click="detail = null">关闭</button>
        </div>
        <p v-if="message" :class="['detail-msg', messageOk ? 'msg-ok' : 'error-text']" data-testid="detail-message">
          {{ message }}
        </p>

        <!-- 开场准备快照 -->
        <section class="detail-block" v-if="detail.readiness">
          <h4>开场准备快照（总控安全核验依据）</h4>
          <div class="snapshot-grid">
            <div>
              <p class="snap-label">已完成的妆发</p>
              <p>{{ detail.readiness.已完成妆发.join('、') || '暂无' }}</p>
            </div>
            <div>
              <p class="snap-label">被批准改用的版本</p>
              <p>
                <span
                  v-for="variant in detail.readiness.已批准版本"
                  :key="variant"
                  class="badge badge-ok"
                >{{ variant }}</span>
                <span v-if="!detail.readiness.已批准版本.length">暂无批准</span>
              </p>
            </div>
            <div>
              <p class="snap-label">仍不得启动的仪式段</p>
              <ul class="block-list">
                <li v-for="seg in detail.readiness.仍不得启动环节" :key="seg" class="block-item">{{ seg }}</li>
                <li v-if="!detail.readiness.仍不得启动环节.length" class="muted">无</li>
              </ul>
            </div>
            <div>
              <p class="snap-label">安全可开场判断</p>
              <p>
                简版：<span :class="['badge', detail.readiness.简版可开场 ? 'badge-ok' : 'badge-muted']">
                  {{ detail.readiness.简版可开场 ? '可开场' : '不可' }}
                </span>
                原版：<span :class="['badge', detail.readiness.原版可开场 ? 'badge-ok' : 'badge-muted']">
                  {{ detail.readiness.原版可开场 ? '可开场' : '不可' }}
                </span>
              </p>
            </div>
          </div>
        </section>

        <!-- 妆发/佩饰步骤 -->
        <section class="detail-block">
          <h4>妆发与佩饰步骤</h4>
          <table class="data-table inner-table">
            <thead><tr><th>步骤</th><th>类别</th><th>需资质</th><th>状态</th><th>办理/确认人</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="step in detail.steps" :key="step.code">
                <td>{{ step.name }}</td>
                <td>{{ step.stage }}</td>
                <td>{{ step.requires_qualification ? '是' : '否' }}</td>
                <td>
                  <span :class="['badge', stepStateClass(step.state)]">{{ step.state }}</span>
                </td>
                <td>{{ step.confirmed_by ?? step.completed_by ?? '—' }}</td>
                <td class="row-actions">
                  <button
                    v-if="step.state !== '已完成'"
                    class="link"
                    type="button"
                    :data-testid="`complete-${step.code}`"
                    :disabled="busy"
                    @click="onCompleteStep(step)"
                  >确认完成</button>
                  <span v-else class="muted">已完成</span>
                </td>
              </tr>
            </tbody>
          </table>
        </section>

        <!-- 缺勤事件 -->
        <section class="detail-block">
          <h4>缺勤事件（同一凭据同时只允许一条进行中）</h4>
          <table v-if="detail.absences.length" class="data-table inner-table">
            <thead><tr><th>#</th><th>缺勤人</th><th>报告时间</th><th>候补预计到场</th><th>原段可等待</th><th>状态</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="absence in detail.absences" :key="absence.id">
                <td>{{ absence.id }}</td>
                <td>{{ absence.staff }}</td>
                <td>{{ absence.reported_at }}</td>
                <td>{{ absence.backup_eta_minutes }} 分钟</td>
                <td>{{ absence.original_wait_minutes }} 分钟</td>
                <td>
                  <span :class="['badge', absence.active ? 'badge-danger' : 'badge-muted']">
                    {{ absence.active ? '进行中' : '已结束' }}
                  </span>
                </td>
                <td class="row-actions">
                  <button v-if="absence.active" class="link" type="button" :disabled="busy"
                          @click="onCloseAbsence(absence.id)">手工结束缺勤</button>
                </td>
              </tr>
            </tbody>
          </table>
          <form v-if="!detail.absences.some((a) => a.active)" class="inline-form" @submit.prevent="onReportAbsence">
            <label><span>缺勤人</span><input v-model="absenceForm.staff" data-testid="absence-staff" required /></label>
            <label><span>候补到场(分钟)</span><input v-model.number="absenceForm.backup_eta" type="number" min="0" required /></label>
            <label><span>原段可等(分钟)</span><input v-model.number="absenceForm.original_wait" type="number" min="0" required /></label>
            <button class="btn primary" type="submit" data-testid="report-absence" :disabled="busy">报告缺勤</button>
          </form>
        </section>

        <!-- 总控批准 -->
        <section class="detail-block" v-if="activeAbsence">
          <h4>总控批准（简版与原版可同时批准）</h4>
          <p class="muted">进行中缺勤 #{{ activeAbsence.id }}；已批准：
            <span v-for="a in approvalsForActive" :key="a.id" class="badge badge-ok">{{ a.variant }}</span>
            <span v-if="!approvalsForActive.length">无</span>
          </p>
          <div class="page-actions">
            <button class="btn" type="button" data-testid="approve-simple" :disabled="busy || variantApproved('简版')"
                    @click="onApprove('简版')">批准不用头饰的简版入场</button>
            <button class="btn" type="button" data-testid="approve-full" :disabled="busy || variantApproved('原版')"
                    @click="onApprove('原版')">批准原版带头饰入场</button>
          </div>
        </section>

        <!-- 开场/改排办理 -->
        <section class="detail-block" v-if="activeAbsence">
          <h4>无接替人员开场办理</h4>
          <p class="muted">
            同一次缺勤只能发出一条生效中的开场/改排提示；同一入场位只能实际使用一次；
            改排/换回原造型仅限尚未开始的环节。
          </p>
          <div class="page-actions">
            <button class="btn primary" type="button" data-testid="open-simple" :disabled="busy"
                    @click="onOpen('简版', '实际开场')">按简版实际开场</button>
            <button class="btn primary" type="button" data-testid="open-full" :disabled="busy"
                    @click="onOpen('原版', '实际开场')">按原版实际开场</button>
            <button class="btn" type="button" data-testid="reschedule-simple" :disabled="busy"
                    @click="onOpen('简版', '改排请求')">简版改排请求</button>
            <button class="btn" type="button" data-testid="reschedule-full" :disabled="busy"
                    @click="onOpen('原版', '改排请求')">换回原版改排</button>
            <button class="btn ghost" type="button" data-testid="mark-started" :disabled="busy"
                    @click="onMarkStarted">标记环节实际开始</button>
          </div>
        </section>

        <!-- 候补补签 -->
        <section class="detail-block">
          <h4>候补到场补签与复核</h4>
          <form class="inline-form" @submit.prevent="onBackupSignin">
            <label><span>候补人员</span><input v-model="backupForm.staff" data-testid="backup-staff" required /></label>
            <label><span>资质编号（佩饰资质必填）</span><input v-model="backupForm.qualification" data-testid="backup-qualification" /></label>
            <button class="btn primary" type="submit" data-testid="backup-signin" :disabled="busy">候补补签并复核</button>
            <button class="btn" type="button" data-testid="recoverable" :disabled="busy" @click="onRecoverable">核对可补办步骤</button>
          </form>
          <div v-if="detail.backup" class="recheck-box">
            <p>候补：{{ detail.backup.staff }}（{{ detail.backup.qualified ? '资质有效' : '无有效资质' }}），补签于 {{ detail.backup.signed_at }}</p>
            <table v-if="detail.last_recheck" class="data-table inner-table">
              <tbody>
                <tr><th>本轮实际开场版本</th><td>{{ detail.last_recheck['本轮实际开场版本'] ?? '尚未实际开场' }}</td></tr>
                <tr><th>入场位已占用</th><td>{{ detail.last_recheck['入场位已占用'] ? '是' : '否' }}</td></tr>
                <tr><th>候补能否接手此入场位</th>
                  <td>
                    <span :class="['badge', detail.last_recheck['候补能否接手入场位'] ? 'badge-ok' : 'badge-danger']">
                      {{ detail.last_recheck['候补能否接手入场位'] ? '可接手' : '不可接手（入场位已核销）' }}
                    </span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

        <!-- 仪式流程交接 -->
        <section class="detail-block">
          <h4>仪式流程交接（关联环节 #{{ detail.关联环节 }}）</h4>
          <p class="muted">实际开场或改排请求会回写到仪式流程记录。</p>
          <ul class="ref-list">
            <li v-for="(ref, idx) in detail.ceremony_link.refs" :key="idx">{{ ref }}</li>
            <li v-if="!detail.ceremony_link.refs.length" class="muted">暂无交接记录</li>
          </ul>
        </section>
      </div>
    </div>

    <footer class="page-foot">
      <span>共 {{ rows.length }} 条开场准备凭据</span>
    </footer>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import {
  approveVariant,
  backupSignin,
  closeAbsence,
  completeStep,
  createCredential,
  getCredential,
  listCredentials,
  markCeremonyStarted,
  recoverableSteps,
  reportAbsence,
  requestOpen,
} from '@/api/opening-readiness'
import type { CredentialDetail } from '@/api/opening-readiness'

const rows = ref<CredentialDetail[]>([])
const showCreate = ref(false)
const busy = ref(false)
const detail = ref<CredentialDetail | null>(null)
const message = ref('')
const messageOk = ref(true)

const emptyCreate = () => ({
  场次名称: '',
  入场位: '',
  关联环节: undefined as number | undefined,
  关联造型: undefined as number | undefined,
  总控: '',
})
const createForm = ref(emptyCreate())
const absenceForm = ref({ staff: '', backup_eta: 3, original_wait: 8 })
const backupForm = ref({ staff: '', qualification: '' })

const activeAbsence = computed(() =>
  detail.value?.absences.find((item) => item.active) ?? null,
)
const approvalsForActive = computed(() => {
  if (!detail.value || !activeAbsence.value) return []
  return detail.value.approvals.filter(
    (item) => item.absence_id === activeAbsence.value?.id && item.active,
  )
})

function variantApproved(variant: string): boolean {
  return approvalsForActive.value.some((item) => item.variant === variant)
}

function stepStateClass(state: string): string {
  if (state === '已完成') return 'badge-ok'
  if (state === '不得启动') return 'badge-danger'
  return 'badge-muted'
}

function notify(ok: boolean, text: string) {
  messageOk.value = ok
  message.value = text
}

async function reload() {
  rows.value = await listCredentials()
}

async function refreshDetail(id: number) {
  detail.value = await getCredential(id)
}

function openCreate() {
  createForm.value = emptyCreate()
  showCreate.value = true
}

async function submitCreate() {
  busy.value = true
  try {
    const values: Record<string, string> = {
      场次名称: createForm.value.场次名称,
      入场位: createForm.value.入场位,
      关联环节: String(createForm.value.关联环节 ?? ''),
      关联造型: String(createForm.value.关联造型 ?? ''),
      总控: createForm.value.总控,
    }
    const result = await createCredential(values)
    if (!result.ok || !result.entry) {
      notify(false, result.message)
      return
    }
    showCreate.value = false
    notify(true, result.message)
    await reload()
    await openDetail(result.entry.id)
  } catch (error) {
    notify(false, error instanceof Error ? error.message : '登记失败')
  } finally {
    busy.value = false
  }
}

async function openDetail(id: number) {
  message.value = ''
  await refreshDetail(id)
}

async function run(
  fn: () => Promise<{ ok: boolean; message: string; entry: CredentialDetail | null }>,
) {
  if (!detail.value) return
  busy.value = true
  try {
    const result = await fn()
    notify(result.ok, result.message)
    if (result.ok && result.entry) {
      detail.value = result.entry
    }
    await reload()
  } catch (error) {
    notify(false, error instanceof Error ? error.message : '操作失败')
  } finally {
    busy.value = false
  }
}

async function onReportAbsence() {
  if (!detail.value) return
  await run(() =>
    reportAbsence(
      detail.value!.id,
      absenceForm.value.staff,
      Number(absenceForm.value.backup_eta),
      Number(absenceForm.value.original_wait),
    ),
  )
  absenceForm.value = { staff: '', backup_eta: 3, original_wait: 8 }
}

async function onCloseAbsence(absenceId: number) {
  if (!detail.value) return
  await run(() => closeAbsence(detail.value!.id, absenceId))
}

async function onApprove(variant: string) {
  if (!detail.value || !activeAbsence.value) return
  await run(() => approveVariant(detail.value!.id, activeAbsence.value!.id, variant))
}

async function onOpen(variant: string, mode: string) {
  if (!detail.value || !activeAbsence.value) return
  await run(() => requestOpen(detail.value!.id, activeAbsence.value!.id, variant, mode))
}

async function onMarkStarted() {
  if (!detail.value) return
  await run(() => markCeremonyStarted(detail.value!.id))
}

async function onCompleteStep(step: CredentialDetail['steps'][number]) {
  if (!detail.value) return
  let staff = window.prompt(`请输入确认「${step.name}」的实际办理人员`)
  if (staff === null) return
  staff = staff.trim()
  if (!staff) {
    notify(false, '未填写办理人员，操作取消')
    return
  }
  let qualification: string | undefined
  if (step.requires_qualification) {
    const input = window.prompt('该佩饰步骤需实际能力授权，请输入资质编号')
    if (input === null) return
    qualification = input.trim()
  }
  await run(() => completeStep(detail.value!.id, step.code, staff, qualification))
}

async function onBackupSignin() {
  if (!detail.value) return
  await run(() =>
    backupSignin(detail.value!.id, backupForm.value.staff, backupForm.value.qualification),
  )
}

async function onRecoverable() {
  if (!detail.value) return
  busy.value = true
  try {
    const result = await recoverableSteps(detail.value.id)
    const names = result.recoverable_steps
      .map((item) => {
        const step = item as { name: string; 可补办: boolean; 阻塞原因?: string }
        return `${step.name}${step.可补办 ? '（可补办）' : `（${step.阻塞原因 || '暂不可补办'}）`}`
      })
      .join('；')
    const blocked = result.blocked_segments.join('、') || '无'
    notify(true, `可补办步骤：${names || '全部完成'}；仍不得启动环节：${blocked}`)
    await refreshDetail(detail.value.id)
  } catch (error) {
    notify(false, error instanceof Error ? error.message : '核对失败')
  } finally {
    busy.value = false
  }
}

onMounted(reload)
</script>

<style scoped>
.modal-wide {
  width: min(960px, 100%);
}
.detail-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
}
.detail-msg {
  padding: 8px 10px;
  border-radius: 6px;
  font-size: 13px;
}
.msg-ok {
  background: #e8f5ec;
  color: #1d6f3c;
}
.detail-block {
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 12px;
  margin: 12px 0;
  background: #fcfdfc;
}
.detail-block h4 {
  margin: 0 0 8px;
  font-size: 14px;
}
.snapshot-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}
.snap-label {
  font-size: 12px;
  color: var(--muted);
  margin: 0 0 4px;
}
.badge {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 12px;
  margin-right: 4px;
}
.badge-ok {
  background: #e8f5ec;
  color: #1d6f3c;
}
.badge-danger {
  background: #fdeceb;
  color: #b42318;
}
.badge-muted {
  background: #eef1f4;
  color: var(--muted);
}
.block-list,
.ref-list {
  margin: 0;
  padding-left: 18px;
  font-size: 13px;
}
.block-item {
  color: #b42318;
}
.muted {
  color: var(--muted);
  font-size: 13px;
}
.inner-table {
  font-size: 12px;
}
.inline-form {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: flex-end;
}
.inline-form label {
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: 12px;
  color: var(--muted);
}
.inline-form input {
  border: 1px solid #9eafa4;
  border-radius: 6px;
  padding: 7px;
}
.recheck-box {
  margin-top: 10px;
  padding: 10px;
  background: #fff;
  border: 1px dashed var(--border);
  border-radius: 8px;
  font-size: 13px;
}
</style>
