import { useEffect, useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { MessageCircle, Settings, Sparkles,Trash2  } from 'lucide-react'
import { Button } from '../../components/ui/button'
import { Input } from '../../components/ui/input'
import { Card, CardContent, CardHeader, CardTitle } from '../../components/ui/card'
import { Badge, PageHeader } from '../../components/shared/CommonUI'
import { useDebounced } from '../../components/shared/RemoteUI'
import { apiRequest } from '@/lib/api'

const initials = (n = '') => n.trim().split(/\s+/).slice(0, 2).map((x) => x[0]).join('').toUpperCase()
const LABELS = { ai: 'Assistant IA', agent: 'Vous' }

function Bubble({ text, mine = false, label }) {
  return (
    <div
      className={`max-w-[78%] break-words whitespace-pre-wrap rounded-2xl p-3 text-xs leading-5 shadow-sm ${
        mine
          ? 'self-end rounded-br-sm bg-primary text-primary-foreground'
          : 'self-start rounded-bl-sm bg-card'
      }`}
    >
      {label && (
        <span className="mb-1 block text-[9px] uppercase opacity-70">
          {label}
        </span>
      )}
      {text}
    </div>
  )
}

export function WhatsAppTab({ onOpenWhatsAppSettings }) {
  const qc = useQueryClient()
  const [msg, setMsg] = useState('')
  const [q, setQ] = useState('')
  const [selId, setSelId] = useState(null)
  const search = useDebounced(q)
  const bottom = useRef(null)

  const { data: convs = [] } = useQuery({
    queryKey: ['wa', 'convs', search],
    queryFn: () => apiRequest(`/api/whatsapp/conversations?search=${encodeURIComponent(search)}`),
    refetchInterval: 4000,
  })
  const activeId = selId ?? convs[0]?.id
  const current = convs.find((c) => c.id === activeId)

  const { data: messages = [] } = useQuery({
    queryKey: ['wa', 'msgs', activeId],
    queryFn: () => apiRequest(`/api/whatsapp/conversations/${activeId}/messages`),
    enabled: !!activeId,
    refetchInterval: 3000,
  })
  const { data: fiche } = useQuery({
    queryKey: ['wa', 'fiche', activeId],
    queryFn: () => apiRequest(`/api/whatsapp/conversations/${activeId}/customer`),
    enabled: !!activeId,
    refetchInterval: 15000,
  })

  const sendMutation = useMutation({
    mutationFn: (text) =>
      apiRequest(`/api/whatsapp/conversations/${activeId}/send`, { method: 'POST', body: { text } }),
    onSuccess: () => { setMsg(''); qc.invalidateQueries({ queryKey: ['wa'] }) },
    onError: (e) => toast.error(e.message),
  })
    const deleteMutation = useMutation({
    mutationFn: ({ id, alsoCustomer }) =>
      apiRequest(`/api/whatsapp/conversations/${id}?also_customer=${alsoCustomer}`, { method: 'DELETE' }),
    onSuccess: (r) => {
      toast.success(r.customer_deleted ? 'Conversation et client supprimés.' : 'Conversation supprimée.')
      setSelId(null)
      qc.invalidateQueries({ queryKey: ['wa'] })
      qc.invalidateQueries({ queryKey: ['customers'] })
    },
    onError: (e) => toast.error(e.message),
  })

  const handleDelete = () => {
    if (!activeId) return
    if (!window.confirm('Supprimer cette conversation et tous ses messages ?')) return
    const alsoCustomer = window.confirm(
      'Supprimer aussi la fiche client ? (impossible si le client a des commandes)'
    )
    deleteMutation.mutate({ id: activeId, alsoCustomer })
  }

  useEffect(() => { bottom.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages.length, activeId])

  const handleSend = () => {
    if (!msg.trim() || !activeId || sendMutation.isPending) return
    sendMutation.mutate(msg.trim())
  }

  return (
    <>
      <PageHeader
        title="Assistant WhatsApp"
        copy="Supervisez les conversations. Les commandes confirmées restent gérées dans Commandes."
        action={
          <Button variant="outline" className="bg-card" onClick={onOpenWhatsAppSettings}>
            <Settings className="size-4" /> Configurer
          </Button>
        }
      />

      <div className="grid gap-4 lg:grid-cols-[.75fr_1.5fr_.75fr]">
        <Card className="min-h-[570px] border-border">
          <CardHeader>
            <CardTitle className="text-sm">
              Conversations <Badge tone="green">{convs.length}</Badge>
            </CardTitle>
            <Input value={q} onChange={(e) => setQ(e.target.value)} className="mt-3 h-9 bg-muted/50 text-xs" placeholder="Rechercher..." />
          </CardHeader>
          <CardContent className="space-y-1 p-2">
            {convs.length === 0 && <p className="p-3 text-xs text-muted-foreground">Aucune conversation.</p>}
            {convs.map((c) => (
              <button
                key={c.id}
                onClick={() => setSelId(c.id)}
                className={`flex w-full items-center gap-3 rounded-xl p-3 text-left ${c.id === activeId ? 'bg-secondary' : 'hover:bg-muted'}`}
              >
                <span className="flex size-9 shrink-0 items-center justify-center rounded-full bg-card text-xs font-bold text-primary">
                  {initials(c.name)}
                </span>
                <span className="min-w-0 flex-1">
                  <b className="block truncate text-xs">{c.name}</b>
                  <small className="line-clamp-1 text-[11px] text-muted-foreground">
                    {c.last_body}
                  </small>
                </span>
              </button>
            ))}
          </CardContent>
        </Card>

        <Card className="flex min-h-[570px] flex-col border-border">
          <CardHeader className="flex flex-row items-center justify-between gap-3 border-b border-border px-4 py-3">
            <div className="flex min-w-0 items-center gap-3">
              <span className="flex size-9 shrink-0 items-center justify-center rounded-full bg-emerald-50 text-emerald-600">
                <MessageCircle className="size-4" />
              </span>

              <div className="min-w-0">
                <CardTitle className="truncate text-sm font-semibold">
                  {current?.name ?? '—'}
                </CardTitle>
                <p className="truncate text-[11px] text-emerald-600">
                  {current?.phone} · Conversation IA
                </p>
              </div>
            </div>

            <button
              type="button"
              onClick={handleDelete}
              disabled={!activeId || deleteMutation.isPending}
              title="Supprimer la conversation"
              aria-label="Supprimer la conversation"
              className="shrink-0 rounded-lg p-2 text-muted-foreground transition-colors hover:bg-red-50 hover:text-red-600 disabled:pointer-events-none disabled:opacity-50"
            >
              <Trash2 className="size-4" />
            </button>
          </CardHeader>
          <CardContent className="flex h-[500px] flex-col gap-4 bg-muted/30 p-5 overflow-hidden">
            <div className="flex-1 overflow-y-auto flex flex-col gap-4">
              {messages.map((m) => (
                <Bubble
                  key={m.id}
                  text={m.body}
                  mine={m.direction === 'out'}
                  label={m.direction === 'out' ? LABELS[m.sender] : null}
                />
              ))}
              <div ref={bottom} />
            </div>
            <div className="flex gap-2">
              <Input
                value={msg}
                onChange={(e) => setMsg(e.target.value)}
                placeholder="Répondre au client…"
                onKeyDown={(e) => e.key === 'Enter' && handleSend()}
              />
              <Button size="icon" onClick={handleSend} disabled={sendMutation.isPending}>
                ↑
              </Button>
            </div>
          </CardContent>
        </Card>

        <Card className="min-h-[570px] border-border">
          <CardHeader>
            <CardTitle className="text-sm">Fiche client</CardTitle>
          </CardHeader>
          <CardContent className="space-y-5">
            <div className="text-center">
              <span className="mx-auto flex size-16 items-center justify-center rounded-full bg-secondary text-lg font-bold text-primary">{initials(fiche?.name)}</span>
              <p className="mt-3 text-sm font-bold">{fiche?.name}</p>
              <p className="text-xs text-muted-foreground">
                {fiche?.since ? `Client depuis ${new Date(fiche.since).toLocaleDateString('fr-FR', { month: 'long', year: 'numeric' })}` : 'Profil en cours de création'}
              </p>
            </div>
            {[
              ['Téléphone', fiche?.phone ?? '—'],
              ['Segment', fiche?.segment ?? '—'],
              ['Achats cumulés', fiche?.registered ? `${Math.round(fiche.total_spent)} DH` : '—'],
              ['Préférence', fiche?.preference ?? '—'],
             ].map(([a, b]) => (
                          <div key={a}>
                            <p className="text-[10px] uppercase text-muted-foreground">{a}</p>
                            <p className="mt-1 text-xs font-semibold">{b}</p>
                          </div>
                        ))}
             {fiche?.suggestion && (
              <div className="rounded-xl bg-secondary p-3 …">
                <Sparkles className="mr-1 inline size-3.5 text-primary" /> Suggérer : {fiche.suggestion}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </>
  )
}