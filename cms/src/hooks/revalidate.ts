import type { CollectionAfterChangeHook, CollectionAfterDeleteHook } from 'payload'
import { revalidatePath } from 'next/cache'

// Any content edit/delete drops the whole ISR cache for the frontend, so the
// next request re-renders fresh. Content volume is low → revalidating all is
// the simplest correct choice (no per-path bookkeeping).
// ponytail: revalidate everything; switch to per-path if rebuild cost ever matters.
function revalidateAll() {
  try {
    revalidatePath('/', 'layout')
  } catch {
    // not in a Next request context (e.g. CLI/seed scripts) — safe to ignore
  }
}

export const revalidateAfterChange: CollectionAfterChangeHook = ({ doc }) => {
  revalidateAll()
  return doc
}

export const revalidateAfterDelete: CollectionAfterDeleteHook = ({ doc }) => {
  revalidateAll()
  return doc
}
