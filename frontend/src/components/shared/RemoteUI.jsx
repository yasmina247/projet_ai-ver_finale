import { useEffect, useState } from 'react'
import { Input } from '../ui/input'
import { Button } from '../ui/button'

export function useDebounced(value, delay = 300) {
  const [v, setV] = useState(value)
  useEffect(() => {
    const t = setTimeout(() => setV(value), delay)
    return () => clearTimeout(t)
  }, [value, delay])
  return v
}

// Liste déroulante avec recherche côté serveur. value / onChange : { id, label }
export function RemotePicker({ value, onChange, fetcher, placeholder, disabled }) {
  const [text, setText] = useState('')
  const [open, setOpen] = useState(false)
  const [options, setOptions] = useState([])
  const search = useDebounced(text)

  useEffect(() => {
    if (!open) return
    let alive = true
    fetcher(search).then((o) => alive && setOptions(o)).catch(() => {})
    return () => { alive = false }
  }, [search, open]) // eslint-disable-line

  return (
    <div className="relative">
      <Input
        disabled={disabled}
        className="h-8 text-sm"
        placeholder={placeholder}
        value={open ? text : value?.label ?? ''}
        onFocus={() => { setText(''); setOpen(true) }}
        onChange={(e) => setText(e.target.value)}
        onBlur={() => setTimeout(() => setOpen(false), 150)}
      />
      {open && (
        <ul className="absolute z-40 mt-1 max-h-56 w-full overflow-auto rounded-md border border-border bg-card p-1 shadow-lg">
          {options.length === 0 && <li className="px-3 py-2 text-xs text-muted-foreground">Aucun résultat</li>}
          {options.map((o) => (
            <li key={o.id}>
              <button
                type="button"
                onMouseDown={() => { onChange(o); setOpen(false) }}
                className="w-full rounded px-3 py-2 text-left text-xs hover:bg-muted"
              >
                {o.label}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

export function Pager({ page, total = 0, pageSize = 15, onChange }) {
  const pages = Math.max(1, Math.ceil(total / pageSize))
  return (
    <div className="mt-3 flex items-center justify-between text-xs text-muted-foreground">
      <span>{total.toLocaleString('fr-FR')} résultat(s)</span>
      <div className="flex items-center gap-2">
        <Button type="button" variant="outline" size="sm" disabled={page <= 1} onClick={() => onChange(page - 1)}>
          Précédent
        </Button>
        <span>Page {page} / {pages}</span>
        <Button type="button" variant="outline" size="sm" disabled={page >= pages} onClick={() => onChange(page + 1)}>
          Suivant
        </Button>
      </div>
    </div>
  )
}