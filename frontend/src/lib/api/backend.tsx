import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { connectBackend } from './startup'
import type { StoredDataset } from './types'

/**
 * Whether the Layer 2/3 service is reachable. Nothing else in the app depends on it: when it is offline every screen keeps
 * its demonstration data, and the one panel that wants live results says so instead of showing numbers.
 */
type State =
  | { status: 'waking' }
  | { status: 'offline' }
  | { status: 'online'; version: string; stored: StoredDataset[] }

interface Backend { state: State; recheck: () => void }
const Ctx = createContext<Backend | null>(null)

export function BackendProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<State>({ status: 'waking' })
  const [tick, setTick] = useState(0)
  const recheck = useCallback(() => { setState({ status: 'waking' }); setTick((t) => t + 1) }, [])

  useEffect(() => {
    let live = true
    const controller = new AbortController()
    connectBackend(controller.signal, () => live && setState((previous) => previous.status === 'waking' ? previous : { status: 'waking' }))
      .then((backend) => live && setState({ status: 'online', ...backend }))
      .catch(() => live && !controller.signal.aborted && setState({ status: 'offline' }))
    return () => { live = false; controller.abort() }
  }, [tick])

  const value = useMemo(() => ({ state, recheck }), [state, recheck])
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}

export function useBackend() {
  const c = useContext(Ctx)
  if (!c) throw new Error('useBackend outside BackendProvider')
  return c
}
