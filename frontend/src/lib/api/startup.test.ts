import { beforeEach, describe, expect, it, vi } from 'vitest'
import { getDatasets, getHealth, getRehearsalStatus } from './client'
import { connectBackend } from './startup'

vi.mock('./client', () => ({
  getHealth: vi.fn(),
  getRehearsalStatus: vi.fn(),
  getDatasets: vi.fn(),
}))

const health = vi.mocked(getHealth)
const readiness = vi.mocked(getRehearsalStatus)
const datasets = vi.mocked(getDatasets)
const datasetResult = { stored_datasets: [] } as never

describe('connectBackend', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    vi.useFakeTimers()
    health.mockResolvedValue({ version: '0.1.0' } as never)
    readiness.mockResolvedValue({} as never)
    datasets.mockResolvedValue(datasetResult)
  })

  it('retries startup, then checks readiness before refreshing datasets', async () => {
    health.mockRejectedValueOnce(new Error('Render is waking'))
    const waking = vi.fn()
    const pending = connectBackend(new AbortController().signal, waking)

    await vi.advanceTimersByTimeAsync(1_000)

    await expect(pending).resolves.toEqual({ version: '0.1.0', stored: [] })
    expect(health).toHaveBeenCalledTimes(2)
    expect(readiness).toHaveBeenCalledOnce()
    expect(datasets).toHaveBeenCalledOnce()
    expect(readiness.mock.invocationCallOrder[0]).toBeLessThan(datasets.mock.invocationCallOrder[0])
    expect(waking).toHaveBeenCalledOnce()
  })

  it('stops after its bounded retries', async () => {
    health.mockRejectedValue(new Error('unavailable'))
    const pending = connectBackend(new AbortController().signal, vi.fn())
    const rejected = expect(pending).rejects.toThrow('unavailable')

    await vi.runAllTimersAsync()
    await rejected

    expect(health).toHaveBeenCalledTimes(10)
    expect(readiness).not.toHaveBeenCalled()
    expect(datasets).not.toHaveBeenCalled()
  })

  it('cancels its backoff and does not issue another health request', async () => {
    health.mockRejectedValueOnce(new Error('waking'))
    const controller = new AbortController()
    const pending = connectBackend(controller.signal, vi.fn())
    await vi.advanceTimersByTimeAsync(0)
    controller.abort()

    await expect(pending).rejects.toThrow('cancelled')
    expect(health).toHaveBeenCalledOnce()
    expect(readiness).not.toHaveBeenCalled()
  })
})
