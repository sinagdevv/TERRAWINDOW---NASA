import { getDatasets, getHealth, getRehearsalStatus } from './client'
import type { StoredDataset } from './types'

// Render Free cold starts were observed at 43 s; cap startup recovery and never retry computation POSTs.
const MAX_STARTUP_MS = 150_000
const RETRY_DELAYS_MS = [0, 1_000, 3_000, 8_000, 15_000, 20_000, 20_000, 20_000, 20_000, 20_000]

function delay(ms: number, signal: AbortSignal) {
  return new Promise<void>((resolve, reject) => {
    if (signal.aborted) {
      reject(new DOMException('The startup check was cancelled.', 'AbortError'))
      return
    }
    const onAbort = () => {
      clearTimeout(timer)
      reject(new DOMException('The startup check was cancelled.', 'AbortError'))
    }
    const timer = setTimeout(() => {
      signal.removeEventListener('abort', onAbort)
      resolve()
    }, ms)
    signal.addEventListener('abort', onAbort, { once: true })
  })
}

export async function connectBackend(signal: AbortSignal, onWaking: () => void): Promise<{ version: string; stored: StoredDataset[] }> {
  const deadline = Date.now() + MAX_STARTUP_MS
  let lastError: unknown

  for (const waitMs of RETRY_DELAYS_MS) {
    if (waitMs) await delay(waitMs, signal)
    if (signal.aborted) throw new DOMException('The startup check was cancelled.', 'AbortError')
    const remaining = deadline - Date.now()
    if (remaining <= 0) break

    try {
      const health = await getHealth(signal, Math.min(20_000, remaining))
      await getRehearsalStatus(signal, Math.min(10_000, deadline - Date.now()))
      const datasets = await getDatasets(signal, Math.min(10_000, deadline - Date.now()))
      return { version: health.version, stored: datasets.stored_datasets }
    } catch (error) {
      if (signal.aborted) throw error
      lastError = error
      onWaking()
    }
  }

  throw lastError ?? new Error('The scientific service did not become ready in time.')
}
