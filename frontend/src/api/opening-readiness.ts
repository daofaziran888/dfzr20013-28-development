import { request } from './client'
import type { ActionResult, EntryRow } from '@/data/types'

/** 开场准备凭据的专用办理接口，业务前置条件由后端服务判定。 */

export type CredentialDetail = EntryRow & {
  steps: Array<{
    code: string
    name: string
    stage: string
    requires_qualification: boolean
    state: string
    completed_by: string | null
    confirmed_by: string | null
    qualification_code: string | null
  }>
  absences: Array<{
    id: number
    staff: string
    reported_at: string
    backup_eta_minutes: number
    original_wait_minutes: number
    active: boolean
    closed_at?: string
  }>
  approvals: Array<{
    id: number
    absence_id: number
    variant: string
    controller: string
    approved_at: string
    active: boolean
  }>
  openings: Array<Record<string, unknown>>
  reschedules: Array<Record<string, unknown>>
  slot_used: boolean
  effective_variant: string | null
  backup: {
    staff: string
    qualification_code: string | null
    qualified: boolean
    signed_at: string
  } | null
  ceremony_link: { ceremony_id: number; state: string; refs: string[] }
  readiness?: {
    已完成妆发: string[]
    佩饰状态: Record<string, unknown>
    已批准版本: string[]
    简版可开场: boolean
    原版可开场: boolean
    仍不得启动环节: string[]
    可补办步骤: Array<Record<string, unknown>>
    入场位已占用: boolean
    当前生效版本: string | null
    候补: Record<string, unknown> | null
  }
  last_recheck?: Record<string, unknown>
}

type CredentialResponse = ActionResult & { entry: CredentialDetail | null }

async function postJson(path: string, body: Record<string, unknown>): Promise<CredentialResponse> {
  const response = await request(path, {
    method: 'POST',
    body: JSON.stringify(body),
  })
  return (await response.json()) as CredentialResponse
}

export async function listCredentials(status?: string): Promise<CredentialDetail[]> {
  const query = new URLSearchParams({ size: '200', page: '1' })
  if (status) query.set('status', status)
  const response = await request(`/api/opening-readiness/credentials?${query}`)
  if (!response.ok) throw new Error('开场准备凭据读取失败')
  const result = (await response.json()) as { items: CredentialDetail[] }
  return result.items
}

export async function getCredential(id: number): Promise<CredentialDetail> {
  const response = await request(`/api/opening-readiness/credentials/${id}`)
  if (!response.ok) throw new Error('凭据详情读取失败')
  const result = (await response.json()) as CredentialResponse
  if (!result.entry) throw new Error(result.message)
  return result.entry
}

export function createCredential(values: Record<string, string>): Promise<CredentialResponse> {
  return postJson('/api/opening-readiness/credentials', { values })
}

export function reportAbsence(
  id: number,
  staff: string,
  backupEta: number,
  originalWait: number,
): Promise<CredentialResponse> {
  return postJson(`/api/opening-readiness/credentials/${id}/absence`, {
    staff,
    backup_eta_minutes: backupEta,
    original_wait_minutes: originalWait,
  })
}

export function closeAbsence(id: number, absenceId: number): Promise<CredentialResponse> {
  return postJson(`/api/opening-readiness/credentials/${id}/absence/close`, { absence_id: absenceId })
}

export function approveVariant(
  id: number,
  absenceId: number,
  variant: string,
): Promise<CredentialResponse> {
  return postJson(`/api/opening-readiness/credentials/${id}/approvals`, {
    absence_id: absenceId,
    variant,
  })
}

export function completeStep(
  id: number,
  stepCode: string,
  staff: string,
  qualificationCode?: string,
): Promise<CredentialResponse> {
  return postJson(`/api/opening-readiness/credentials/${id}/steps`, {
    step_code: stepCode,
    staff,
    qualification_code: qualificationCode || null,
  })
}

export function requestOpen(
  id: number,
  absenceId: number,
  variant: string,
  mode: string,
): Promise<CredentialResponse> {
  return postJson(`/api/opening-readiness/credentials/${id}/open-requests`, {
    absence_id: absenceId,
    variant,
    mode,
  })
}

export function markCeremonyStarted(id: number): Promise<CredentialResponse> {
  return postJson(`/api/opening-readiness/credentials/${id}/ceremony-started`, {})
}

export function backupSignin(
  id: number,
  staff: string,
  qualificationCode?: string,
): Promise<CredentialResponse> {
  return postJson(`/api/opening-readiness/credentials/${id}/backup-signin`, {
    staff,
    qualification_code: qualificationCode || null,
  })
}

export async function recoverableSteps(
  id: number,
): Promise<{ recoverable_steps: unknown[]; blocked_segments: string[] }> {
  const response = await request(`/api/opening-readiness/credentials/${id}/recoverable`)
  if (!response.ok) throw new Error('可补办步骤读取失败')
  return (await response.json()) as {
    recoverable_steps: unknown[]
    blocked_segments: string[]
  }
}
