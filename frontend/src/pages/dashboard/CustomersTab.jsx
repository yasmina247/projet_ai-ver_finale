import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { Plus, TrendingUp, Users, MoreHorizontal, Edit2, Trash2, X,UserPlus} from 'lucide-react'
import { Button } from '../../components/ui/button'
import { Card } from '../../components/ui/card'
import { Input } from '../../components/ui/input'
import { Field, Badge, PageHeader, StatCard, Toolbar } from '../../components/shared/CommonUI'
import { apiRequest } from '@/lib/api'
import { useAuth } from '@/lib/auth'

const EMPTY_FORM = { nom: '', tel: '', email: '', prix: '', commandes: '', statut: 'Occasionnel' }
const SEGMENTS = ['Fidèle', 'Régulier', 'Occasionnel']
const TONES = { Fidèle: 'green', Régulier: 'blue', Occasionnel: 'slate' }

const toUi = (x) => ({
  id: x.id, nom: x.full_name, tel: x.phone, email: x.email,
  prix: x.total_spent, commandes: x.orders_count, statut: x.segment,
})

export function CustomersTab() {
  const { user } = useAuth()
  const qc = useQueryClient()
  const base = ['customers', user.id]

  const { data: customers = [], isLoading } = useQuery({
    queryKey: [...base, 'list'],
    queryFn: async () => (await apiRequest('/api/customers')).map(toUi),
  })
  const { data: stats } = useQuery({
    queryKey: [...base, 'stats'],
    queryFn: () => apiRequest('/api/customers/stats'),
  })

  const [q, setQ] = useState('')
  const [isFormOpen, setIsFormOpen] = useState(false)
  const [editingId, setEditingId] = useState(null)   // UUID
  const [openMenuId, setOpenMenuId] = useState(null)
  const [form, setForm] = useState(EMPTY_FORM)

  const closeForm = () => { setIsFormOpen(false); setEditingId(null) }

  const openCreateForm = () => { setEditingId(null); setForm(EMPTY_FORM); setIsFormOpen(true) }

  const openEditForm = (c) => {
    setOpenMenuId(null)
    setEditingId(c.id)
    setForm({
      nom: c.nom, tel: c.tel, email: c.email,
      prix: String(c.prix), commandes: String(c.commandes), statut: c.statut,
    })
    setIsFormOpen(true)
  }

  const saveMutation = useMutation({
    mutationFn: () => {
      const body = {
        full_name: form.nom, phone: form.tel, email: form.email,
        total_spent: Number(form.prix), orders_count: Number(form.commandes), segment: form.statut,
      }
      return editingId
        ? apiRequest(`/api/customers/${editingId}`, { method: 'PUT', body })
        : apiRequest('/api/customers', { method: 'POST', body })
    },
    onSuccess: () => {
      toast.success(editingId ? 'Client modifié.' : 'Client ajouté.')
      qc.invalidateQueries({ queryKey: base })
      closeForm()
    },
    onError: (e) => toast.error(e.message),
  })

  const deleteMutation = useMutation({
    mutationFn: (id) => apiRequest(`/api/customers/${id}`, { method: 'DELETE' }),
    onSuccess: () => { toast.success('Client supprimé.'); qc.invalidateQueries({ queryKey: base }) },
    onError: (e) => toast.error(e.message),
  })

  const handleDelete = (id) => { setOpenMenuId(null); deleteMutation.mutate(id) }

  const handleSaveCustomer = (e) => {
    e.preventDefault()
    if (!form.nom.trim() || !form.tel.trim() || !form.email.trim() || form.prix === '' || form.commandes === '') {
      return toast.error('Veuillez remplir tous les champs obligatoires.')
    }
    saveMutation.mutate()
  }

  const rows = customers.filter((c) =>
    `${c.nom} ${c.email}`.toLowerCase().includes(q.toLowerCase())
  )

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

              <Field label="Téléphone *">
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

          {/* Bloc 2 : Suivi commercial */}
          <div className="rounded-lg border border-border/80 bg-muted/25 p-3">
            <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
              Suivi commercial
            </p>

            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              <Field label="Montant total (DH) *">
                <Input
                  type="number"
                  min="0"
                  value={form.prix}
                  onChange={(e) => setForm({ ...form, prix: e.target.value })}
                  placeholder="Ex : 1450"
                  className="h-8 text-sm"
                />
              </Field>

              <Field label="Nombre de commandes *">
                <Input
                  type="number"
                  min="0"
                  value={form.commandes}
                  onChange={(e) => setForm({ ...form, commandes: e.target.value })}
                  placeholder="Ex : 3"
                  className="h-8 text-sm"
                />
              </Field>

              <Field label="Statut">
                <select
                  value={form.statut}
                  onChange={(e) => setForm({ ...form, statut: e.target.value })}
                  className="h-8 w-full rounded-md border border-input bg-background px-2.5 text-sm text-foreground focus:border-primary focus:outline-none"
                >
                  {SEGMENTS.map((s) => (
                    <option key={s} value={s}>
                      {s}
                    </option>
                  ))}
                </select>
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
        <StatCard label="Clients actifs" value={String(stats?.active ?? '–')} delta="Total" icon={Users} />
        <StatCard label="Nouveaux ce mois" value={String(stats?.new_this_month ?? '–')} delta="Ce mois-ci" icon={Users} />
        <StatCard
          label="Taux de retour"
          value={stats ? `${String(stats.return_rate).replace('.', ',')}%` : '–'}
          delta="≥ 2 commandes"
          icon={TrendingUp}
        />
      </div>
      <div className="mt-5">
        <Toolbar q={q} set={setQ} />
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
                    {customer.tel} · {customer.email}
                  </p>
                </div>

                <span className="hidden text-right sm:block">
                  <b className="block text-sm">
                    {customer.prix} DH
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
      </div>
    </>
  )
}