import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { Edit2, Check, Clock3, MoreHorizontal, Trash2, Package, Plus, X, PackagePlus } from 'lucide-react'
import { Button } from '../../components/ui/button'
import { Input } from '../../components/ui/input'
import { Card } from '../../components/ui/card'
import { Badge, PageHeader, StatCard, Toolbar, Field } from '../../components/shared/CommonUI'
import { Pager, RemotePicker, useDebounced } from '../../components/shared/RemoteUI'
import { apiRequest } from '@/lib/api'

const EMPTY_ORDER_FORM = { client: null, product: null, qty: '1', date: '', statut: 'En attente' }
const STATUSES = ['En attente', 'Expédiée', 'Livrée', 'Annulée', 'Retournée']
const TONES = { Livrée: 'green', 'En attente': 'amber', Annulée: 'red', Retournée: 'red', Expédiée: 'blue' }
const PAGE_SIZE = 15

const toUi = (x) => ({
  id: x.id, ref: x.reference, c: x.customer_name, p: x.description, date: x.order_date,
  total: x.total, status: x.status, customerId: x.customer_id, productId: x.product_id, qty: x.quantity,
})

const fetchCustomers = async (s) =>
  (await apiRequest(`/api/customers?${new URLSearchParams({ search: s, page_size: 8 })}`)).items.map((c) => ({
    id: c.id, label: `${c.full_name}${c.email ? ' — ' + c.email : ''}`,
  }))

const fetchProducts = async (s) =>
  (await apiRequest(`/api/products?${new URLSearchParams({ search: s, page_size: 8 })}`)).items.map((p) => ({
    id: p.id, label: `${p.name} (${p.price} DH · stock ${p.stock})`,
  }))

export function OrdersTab() {
  const qc = useQueryClient()
  const [q, setQ] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [page, setPage] = useState(1)
  const search = useDebounced(q)

  const { data, isLoading } = useQuery({
    queryKey: ['orders', 'list', search, statusFilter, page],
    queryFn: async () => {
      const qs = new URLSearchParams({ search, status: statusFilter, page, page_size: PAGE_SIZE })
      const d = await apiRequest(`/api/orders?${qs}`)
      return { ...d, items: d.items.map(toUi) }
    },
    placeholderData: (prev) => prev,
  })
  const rows = data?.items ?? []
  const { data: stats } = useQuery({
    queryKey: ['orders', 'stats'],
    queryFn: () => apiRequest('/api/orders/stats'),
  })

  const [isOrderFormOpen, setIsOrderFormOpen] = useState(false)
  const [editingOrderId, setEditingOrderId] = useState(null)
  const [openMenuId, setOpenMenuId] = useState(null)
  const [orderForm, setOrderForm] = useState(EMPTY_ORDER_FORM)

  const closeForm = () => { setIsOrderFormOpen(false); setEditingOrderId(null) }

  const refresh = () => {
    qc.invalidateQueries({ queryKey: ['orders'] })
    qc.invalidateQueries({ queryKey: ['products'] })
    qc.invalidateQueries({ queryKey: ['inventory'] })
  }

  const saveMutation = useMutation({
    mutationFn: () => {
      const body = {
        customer_id: orderForm.client.id,
        product_id: orderForm.product?.id ?? null,
        quantity: Number(orderForm.qty),
        order_date: orderForm.date,
        status: orderForm.statut,
      }
      return editingOrderId
        ? apiRequest(`/api/orders/${editingOrderId}`, { method: 'PUT', body })
        : apiRequest('/api/orders', { method: 'POST', body })
    },
    onSuccess: () => {
      toast.success(editingOrderId ? 'Commande mise à jour.' : 'Commande ajoutée.')
      refresh()
      closeForm()
    },
    onError: (e) => toast.error(e.message),
  })

  const deleteMutation = useMutation({
    mutationFn: (id) => apiRequest(`/api/orders/${id}`, { method: 'DELETE' }),
    onSuccess: () => { toast.success('Commande supprimée.'); refresh() },
    onError: (e) => toast.error(e.message),
  })

  const handleSaveOrder = (e) => {
    e.preventDefault()
    if (!orderForm.client || !orderForm.date || (!editingOrderId && (!orderForm.product || Number(orderForm.qty) < 1))) {
      return toast.error('Tous les champs sont obligatoires.')
    }
    saveMutation.mutate()
  }

  const openCreateOrderForm = () => { setEditingOrderId(null); setOrderForm(EMPTY_ORDER_FORM); setIsOrderFormOpen(true) }

  const openEditOrderForm = (o) => {
    setOpenMenuId(null)
    setEditingOrderId(o.id)
    setOrderForm({
      client: { id: o.customerId, label: o.c },
      product: { id: o.productId, label: o.p },
      qty: String(o.qty), date: o.date, statut: o.status,
    })
    setIsOrderFormOpen(true)
  }

  const handleDeleteOrder = (id) => { setOpenMenuId(null); deleteMutation.mutate(id) }

  return (
    <>
      <PageHeader
        title="Commandes"
        copy="Le centre de contrôle de toutes vos ventes, y compris WhatsApp."
        action={
          <Button onClick={openCreateOrderForm}>
            <Plus className="size-4" /> Nouvelle commande
          </Button>
        }
      />
      {/* Formulaire complet d'ajout commande */}
      {isOrderFormOpen && (
      <Card className="mb-5 overflow-hidden rounded-xl border-2 border-border bg-card shadow-sm">
        {/* En-tête fin */}
        <div className="flex items-center justify-between border-b border-border bg-muted/40 px-4 py-2.5">
          <div className="flex items-center gap-2">
            <span className="flex size-6 items-center justify-center rounded-md bg-primary/10 text-primary">
              <PackagePlus className="size-3.5" />
            </span>
            <h2 className="text-sm font-semibold text-foreground">
              {editingOrderId
                ? `Modifier la commande (#SS-${editingOrderId})`
                : 'Nouvelle commande'}
            </h2>
            <span className="hidden text-xs text-muted-foreground sm:inline">
              — Informations et suivi de la commande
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

        <form onSubmit={handleSaveOrder} className="space-y-3 p-4">
          {/* Bloc 1 : Identification & Client */}
          {/* Bloc 2 : Détails & Suivi */}
          <div className="rounded-lg border border-border/80 bg-background/60 p-3">
            <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
              Client & Suivi
            </p>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              <Field label="Client *">
                <RemotePicker
                  value={orderForm.client}
                  onChange={(v) => setOrderForm({ ...orderForm, client: v })}
                  fetcher={fetchCustomers}
                  placeholder="Rechercher un client…"
                />
              </Field>
              <Field label="Date *">
                <Input type="date" value={orderForm.date} className="h-8 text-sm"
                  onChange={(e) => setOrderForm({ ...orderForm, date: e.target.value })} />
              </Field>
              <Field label="Statut *">
                <select
                  value={orderForm.statut}
                  onChange={(e) => setOrderForm({ ...orderForm, statut: e.target.value })}
                  className="h-8 w-full rounded-md border border-input bg-background px-2.5 text-sm text-foreground focus:border-primary focus:outline-none"
                >
                  {STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
                </select>
              </Field>
            </div>
          </div>

          <div className="rounded-lg border border-border/80 bg-muted/25 p-3">
            <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
              Article {editingOrderId && '(non modifiable)'} — le montant est calculé automatiquement
            </p>
            <div className="grid gap-3 sm:grid-cols-3">
              <div className="sm:col-span-2">
                <Field label="Produit *">
                  <RemotePicker
                    disabled={!!editingOrderId}
                    value={orderForm.product}
                    onChange={(v) => setOrderForm({ ...orderForm, product: v })}
                    fetcher={fetchProducts}
                    placeholder="Rechercher un produit…"
                  />
                </Field>
              </div>
              <Field label="Quantité *">
                <Input type="number" min="1" disabled={!!editingOrderId} value={orderForm.qty} className="h-8 text-sm"
                  onChange={(e) => setOrderForm({ ...orderForm, qty: e.target.value })} />
              </Field>
            </div>
          </div>

          {/* Pied compact */}
          <div className="flex items-center justify-end gap-2 pt-1">
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={closeForm}
            >
              Annuler
            </Button>

            <Button size="sm" type="submit" disabled={saveMutation.isPending}>
              {saveMutation.isPending
                ? 'Enregistrement...'
                : editingOrderId
                  ? 'Enregistrer les modifications'
                  : 'Ajouter la commande'}
            </Button>
          </div>
        </form>
      </Card>
    )}
      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard label="À traiter" value={String(stats?.to_process ?? '–')} delta="Aujourd’hui" icon={Clock3} />
        <StatCard label="En livraison" value={String(stats?.shipping ?? '–')} delta="En cours" icon={Package} />
        <StatCard label="Livrées ce mois" value={String(stats?.delivered_30d ?? '–')} delta="Ce mois-ci" icon={Check} />
      </div>
      <div className="mt-5">
        <Toolbar
          q={q}
          set={(v) => { setQ(v); setPage(1) }}
          button={
            <select
              value={statusFilter}
              onChange={(e) => { setStatusFilter(e.target.value); setPage(1) }}
              className="h-10 rounded-md border border-input bg-card px-3 text-xs"
            >
              <option value="">Tous les statuts</option>
              {STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
            </select>
          }
        />
        <Card className="overflow-hidden border-border">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[700px] text-left text-sm">
              <thead className="bg-muted/50 text-[10px] uppercase text-muted-foreground">
                <tr>
                  {['Commande', 'Client', 'Date', 'Montant', 'Statut', 'Actions'].map((x) => (
                    <th key={x} className="px-5 py-4">{x}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {isLoading && <tr><td colSpan={6} className="px-5 py-8 text-center text-muted-foreground">Chargement…</td></tr>}
                {rows.map((o) => (
                  <tr key={o.id} className="hover:bg-muted/30">
                    <td className="px-5 py-4 font-bold">
                      {o.ref}
                      <span className="mt-1 block text-xs font-normal text-muted-foreground">
                        {o.p}
                      </span>
                    </td>

                    <td className="px-5 py-4">
                      {o.c}
                    </td>

                    <td className="px-5 py-4 text-xs text-muted-foreground">
                      {o.date}
                    </td>

                    <td className="px-5 py-4 font-bold">
                      {o.total} DH
                    </td>

                    <td className="px-5 py-4">
                      <Badge tone={TONES[o.status] ?? 'blue'}>{o.status}</Badge>
                    </td>

                    <td className="relative px-5 py-4">
                      <button
                        type="button"
                        onClick={() =>
                          setOpenMenuId(
                            openMenuId === o.id
                              ? null
                              : o.id
                          )
                        }
                        className="rounded-lg p-1.5 hover:bg-muted"
                      >
                        <MoreHorizontal className="size-4 text-muted-foreground" />
                      </button>

                      {openMenuId === o.id && (
                        <div className="absolute right-4 top-12 z-30 w-36 rounded-xl border border-border bg-card p-1.5 shadow-lg">

                          <button
                            type="button"
                            onClick={() => openEditOrderForm(o)}
                            className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium hover:bg-muted"
                          >
                            <Edit2 className="size-3.5 text-primary" />
                            Modifier
                          </button>

                          <button
                            type="button"
                            onClick={() => handleDeleteOrder(o.id)}
                            className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium text-red-600 hover:bg-red-50"
                          >
                            <Trash2 className="size-3.5" />
                            Supprimer
                          </button>

                        </div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
        <Pager page={page} total={data?.total ?? 0} pageSize={PAGE_SIZE} onChange={setPage} />
      </div>
    </>
  )
}