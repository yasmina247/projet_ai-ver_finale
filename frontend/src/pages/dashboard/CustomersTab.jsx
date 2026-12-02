import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { Plus, TrendingUp, Users, MoreHorizontal, Edit2, Trash2, X, UserPlus } from 'lucide-react'
import { Button } from '../../components/ui/button'
import { Card } from '../../components/ui/card'
import { Input } from '../../components/ui/input'
import { Field, Badge, PageHeader, StatCard, Toolbar } from '../../components/shared/CommonUI'
import { Pager, useDebounced } from '../../components/shared/RemoteUI'
import { apiRequest } from '@/lib/api'

const EMPTY_FORM = { nom: '', tel: '', email: '' }
const PAGE_SIZE = 15

const toUi = (x) => ({
  id: x.id, nom: x.full_name, tel: x.phone, email: x.email,
  prix: x.total_spent, commandes: x.orders_count, statut: x.segment,
})

export function CustomersTab() {
  const qc = useQueryClient()
  const [q, setQ] = useState('')
  const [page, setPage] = useState(1)
  const search = useDebounced(q)

  const { data, isLoading } = useQuery({
    queryKey: ['customers', 'list', search, page],
    queryFn: async () => {
      const qs = new URLSearchParams({ search, page, page_size: PAGE_SIZE })
      const d = await apiRequest(`/api/customers?${qs}`)
      return { ...d, items: d.items.map(toUi) }
    },
    placeholderData: (prev) => prev,
  })
  const rows = data?.items ?? []
  const { data: stats } = useQuery({
    queryKey: ['customers', 'stats'],
    queryFn: () => apiRequest('/api/customers/stats'),
  })

  const [isFormOpen, setIsFormOpen] = useState(false)
  const [editingId, setEditingId] = useState(null)
  const [openMenuId, setOpenMenuId] = useState(null)
  const [form, setForm] = useState(EMPTY_FORM)

  const closeForm = () => { setIsFormOpen(false); setEditingId(null) }
  const openCreateForm = () => { setEditingId(null); setForm(EMPTY_FORM); setIsFormOpen(true) }
  const openEditForm = (c) => {
    setOpenMenuId(null)
    setEditingId(c.id)
    setForm({ nom: c.nom, tel: c.tel || '', email: c.email || '' })
    setIsFormOpen(true)
  }

  const saveMutation = useMutation({
    mutationFn: () => {
      const body = { full_name: form.nom, phone: form.tel, email: form.email }
      return editingId
        ? apiRequest(`/api/customers/${editingId}`, { method: 'PUT', body })
        : apiRequest('/api/customers', { method: 'POST', body })
    },
    onSuccess: () => {
      toast.success(editingId ? 'Client modifié.' : 'Client ajouté.')
      qc.invalidateQueries({ queryKey: ['customers'] })
      closeForm()
    },
    onError: (e) => toast.error(e.message),
  })

  const deleteMutation = useMutation({
    mutationFn: (id) => apiRequest(`/api/customers/${id}`, { method: 'DELETE' }),
    onSuccess: () => { toast.success('Client supprimé.'); qc.invalidateQueries({ queryKey: ['customers'] }) },
    onError: (e) => toast.error(e.message),
  })

  const handleDelete = (id) => { setOpenMenuId(null); deleteMutation.mutate(id) }

  const handleSaveCustomer = (e) => {
    e.preventDefault()
    if (!form.nom.trim() || !form.email.trim()) {
      return toast.error('Nom et e-mail obligatoires.')
    }
    saveMutation.mutate()
  }

  return (
    <>
      <PageHeader
        title="Clients"
        copy="Comprenez vos clients et développez les relations qui comptent."
        action={
          <Button onClick={openCreateForm}>
            <Plus className="size-4" /> Ajouter un client
          </Button>
        }
      />
      {isFormOpen && (
      <Card className="mb-5 overflow-hidden rounded-xl border-2 border-border bg-card shadow-sm">
        {/* En-tête fin */}
        <div className="flex items-center justify-between border-b border-border bg-muted/40 px-4 py-2.5">
          <div className="flex items-center gap-2">
            <span className="flex size-6 items-center justify-center rounded-md bg-primary/10 text-primary">
              <UserPlus className="size-3.5" />
            </span>
            <h2 className="text-sm font-semibold text-foreground">
              {editingId ? 'Modifier le client' : 'Nouveau client'}
            </h2>
            <span className="hidden text-xs text-muted-foreground sm:inline">
              — Informations et suivi client
            </span>
          </div>

          <button
            type="button"
            onClick={closeForm}
            aria-label="Fermer le formulaire"
            className="rounded-md p-1 text-muted-foreground transition-colors hover:bg-muted hover:text-foreground"
          >
            <X className="size-4" />
          </button>
        </div>

        <form onSubmit={handleSaveCustomer} className="space-y-3 p-4">
          {/* Bloc 1 : Coordonnées */}
          <div className="rounded-lg border border-border/80 bg-background/60 p-3">
            <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
              Coordonnées
            </p>

            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              <Field label="Nom complet *">
                <Input
                  value={form.nom}
                  onChange={(e) => setForm({ ...form, nom: e.target.value })}
                  placeholder="Ex : Youssef El Mansouri"
                  className="h-8 text-sm"
                />
              </Field>

              <Field label="Téléphone ">
                <Input
                  value={form.tel}
                  onChange={(e) => setForm({ ...form, tel: e.target.value })}
                  placeholder="+212 6XX XX XX XX"
                  className="h-8 text-sm"
                />
              </Field>

              <Field label="Email *">
                <Input
                  type="email"
                  value={form.email}
                  onChange={(e) => setForm({ ...form, email: e.target.value })}
                  placeholder="client@exemple.com"
                  className="h-8 text-sm"
                />
              </Field>
            </div>
          </div>

          {/* Pied compact */}
          <div className="flex items-center justify-end gap-2 pt-1">
            <Button variant="outline" size="sm" type="button" onClick={closeForm}>
              Annuler
            </Button>

            <Button size="sm" type="submit" disabled={saveMutation.isPending}>
              {saveMutation.isPending
                ? 'Enregistrement...'
                : editingId
                  ? 'Enregistrer les modifications'
                  : 'Ajouter le client'}
            </Button>
          </div>
        </form>
      </Card>
    )}
      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard label="Clients actifs" value={String(stats?.active ?? '–')} delta="30 derniers jours" icon={Users} />
        <StatCard label="Nouveaux ce mois" value={String(stats?.new_this_month ?? '–')} delta="30 derniers jours" icon={Users} />
        <StatCard label="Taux de retour" value={stats ? `${String(stats.return_rate).replace('.', ',')}%` : '–'} delta="≥ 2 commandes" icon={TrendingUp} />
      </div>
      <div className="mt-5">
        <Toolbar q={q} set={(v) => { setQ(v); setPage(1) }} />
        <Card className="border-border p-5">
          <div className="space-y-4">
            {isLoading && <p className="py-6 text-center text-sm text-muted-foreground">Chargement…</p>}
            {rows.map((customer) => (

              <div
                key={customer.id}
                className="flex items-center gap-3 border-b border-border pb-4 last:border-0"
              >

                <span className="flex size-10 items-center justify-center rounded-full bg-secondary text-xs font-bold text-primary">
                  {(customer.nom || 'U')
                    .trim()
                    .split(/\s+/)
                    .slice(0, 2)
                    .map((x) => x[0])
                    .join('')
                    .toUpperCase()}
                </span>

                <div className="flex-1">
                  <b className="text-sm">
                    {customer.nom}
                  </b>

                  <p className="text-xs text-muted-foreground">
                    {customer.tel || '—'} · {customer.email}
                  </p>
                </div>

                <span className="hidden text-right sm:block">
                  <b className="block text-sm">
                    {Math.round(customer.prix)} €
                  </b>

                  <small className="text-xs text-muted-foreground">
                    {customer.commandes} commandes
                  </small>
                </span>

                <Badge
                  tone={
                    customer.statut === 'Fidèle'
                      ? 'green'
                      : customer.statut === 'Régulier'
                      ? 'blue'
                      : 'slate'
                  }
                >
                  {customer.statut}
                </Badge>

                <div className="relative">

                  <button
                    type="button"
                    onClick={() =>
                      setOpenMenuId(
                        openMenuId === customer.id
                          ? null
                          : customer.id
                      )
                    }
                    className="rounded-lg p-1.5 hover:bg-muted"
                  >
                    <MoreHorizontal className="size-4" />
                  </button>

                  {openMenuId === customer.id && (
                    <div className="absolute right-0 top-8 z-20 w-36 rounded-xl border border-border bg-card p-1.5 shadow-lg">

                      <button
                        type="button"
                        onClick={() => openEditForm(customer)}
                        className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-xs hover:bg-muted"
                      >
                        <Edit2 className="size-3.5 text-blue-500" />
                        Modifier
                      </button>

                      <button
                        type="button"
                        onClick={() => handleDelete(customer.id)}
                        className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-xs text-red-600 hover:bg-red-50"
                      >
                        <Trash2 className="size-3.5" />
                        Supprimer
                      </button>

                    </div>
                  )}

                </div>

              </div>

            ))}

          </div>
        </Card>
        <Pager page={page} total={data?.total ?? 0} pageSize={PAGE_SIZE} onChange={setPage} />
      </div>
    </>
  )
}