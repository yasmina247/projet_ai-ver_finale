import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { Edit2, MoreHorizontal, Plus, Trash2, X, PackagePlus } from 'lucide-react'
import { Button } from '../../components/ui/button'
import { Input } from '../../components/ui/input'
import { Card } from '../../components/ui/card'
import { Badge, Field, PageHeader, Toolbar } from '../../components/shared/CommonUI'
import { Pager, useDebounced } from '../../components/shared/RemoteUI'
import { apiRequest } from '@/lib/api'

const EMPTY_FORM = { n: '', sku: '', cat: '', p: '', stock: '' }
const TONES = { Rupture: 'red', 'Stock faible': 'amber', 'En stock': 'green' }
const PAGE_SIZE = 15

const toUi = (x) => ({
  id: x.id, n: x.name, sku: x.sku, cat: x.category, p: x.price, stock: x.stock, status: x.status,
})

export function ProductsTab() {
  const qc = useQueryClient()
  const [q, setQ] = useState('')
  const [catFilter, setCatFilter] = useState('')
  const [page, setPage] = useState(1)
  const search = useDebounced(q)

  const { data: cats = [] } = useQuery({
    queryKey: ['products', 'categories'],
    queryFn: () => apiRequest('/api/products/categories'),
    staleTime: Infinity,
  })
  const { data, isLoading } = useQuery({
    queryKey: ['products', 'list', search, catFilter, page],
    queryFn: async () => {
      const qs = new URLSearchParams({ search, category: catFilter, page, page_size: PAGE_SIZE })
      const d = await apiRequest(`/api/products?${qs}`)
      return { ...d, items: d.items.map(toUi) }
    },
    placeholderData: (prev) => prev,
  })
  const rows = data?.items ?? []

  const [openMenuId, setOpenMenuId] = useState(null)
  const [isFormOpen, setIsFormOpen] = useState(false)
  const [editingId, setEditingId] = useState(null)
  const [form, setForm] = useState(EMPTY_FORM)

  const closeForm = () => { setIsFormOpen(false); setEditingId(null) }
  const openCreateForm = () => { setEditingId(null); setForm(EMPTY_FORM); setIsFormOpen(true) }
  const openEditForm = (p) => {
    setOpenMenuId(null)
    setEditingId(p.id)
    setForm({ n: p.n, sku: p.sku, cat: p.cat, p: String(p.p), stock: String(p.stock) })
    setIsFormOpen(true)
  }

  const refresh = () => {
    qc.invalidateQueries({ queryKey: ['products'] })
    qc.invalidateQueries({ queryKey: ['inventory'] })
  }

  const saveMutation = useMutation({
    mutationFn: () => {
      const body = { name: form.n, sku: form.sku, category: form.cat, price: Number(form.p), stock: Number(form.stock) }
      return editingId
        ? apiRequest(`/api/products/${editingId}`, { method: 'PUT', body })
        : apiRequest('/api/products', { method: 'POST', body })
    },
    onSuccess: () => {
      toast.success(editingId ? 'Produit mis à jour avec succès.' : 'Nouveau produit ajouté au catalogue.')
      refresh()
      closeForm()
    },
    onError: (e) => toast.error(e.message),
  })

  const deleteMutation = useMutation({
    mutationFn: (id) => apiRequest(`/api/products/${id}`, { method: 'DELETE' }),
    onSuccess: () => { toast.success('Produit supprimé.'); refresh() },
    onError: (e) => toast.error(e.message),
  })

  const handleDelete = (id) => { setOpenMenuId(null); deleteMutation.mutate(id) }

  const handleSaveProduct = (e) => {
    e.preventDefault()
    if (!form.n.trim() || !form.sku.trim() || !form.cat || form.p === '' || form.stock === '') {
      return toast.error('Veuillez remplir tous les champs obligatoires.')
    }
    saveMutation.mutate()
  }

  return (
    <>
      <PageHeader
        title="Produits"
        copy="Gérez votre catalogue et gardez une offre toujours à jour."
        action={
          <Button onClick={openCreateForm}>
            <Plus className="size-4" /> Ajouter un produit
          </Button>
        }
      />

      {/* Formulaire complet d'ajout / modification */}
      {isFormOpen && (
        <Card className="mb-5 overflow-hidden rounded-xl border-2 border-border bg-card shadow-sm">
          {/* En-tête fin */}
          <div className="flex items-center justify-between border-b border-border bg-muted/40 px-4 py-2.5">
            <div className="flex items-center gap-2">
              <span className="flex size-6 items-center justify-center rounded-md bg-primary/10 text-primary">
                <PackagePlus className="size-3.5" />
              </span>
              <h2 className="text-sm font-semibold text-foreground">
                {editingId ? `Modifier le produit (${form.sku})` : 'Nouveau produit'}
              </h2>
              <span className="hidden text-xs text-muted-foreground sm:inline">
                — Caractéristiques de l’article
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

          <form onSubmit={handleSaveProduct} className="space-y-3 p-4">
            {/* Bloc 1 : Identification */}
            <div className="rounded-lg border border-border/80 bg-background/60 p-3">
              <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
                Fiche article
              </p>

              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                <Field label="Nom du produit *">
                  <Input
                    placeholder="Ex: Caftan velours Fès"
                    value={form.n}
                    onChange={(e) => setForm({ ...form, n: e.target.value })}
                    className="h-8 text-sm"
                  />
                </Field>

                <Field label="Référence (SKU) *">
                  <Input
                    placeholder="Ex: CAF-305"
                    value={form.sku}
                    onChange={(e) => setForm({ ...form, sku: e.target.value })}
                    className="h-8 text-sm"
                  />
                </Field>

                <Field label="Catégorie *">
                  <select
                    value={form.cat}
                    onChange={(e) => setForm({ ...form, cat: e.target.value })}
                    className="h-8 w-full rounded-md border border-input bg-background px-2.5 text-sm text-foreground focus:border-primary focus:outline-none"
                  >
                    <option value="">Choisir…</option>
                    {cats.map((c) => <option key={c} value={c}>{c}</option>)}
                  </select>
                </Field>
              </div>
            </div>

            {/* Bloc 2 : Prix, Stock & Statut */}
            <div className="rounded-lg border border-border/80 bg-muted/25 p-3">
              <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
                Prix, Stock & Statut
              </p>

              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                <Field label="Prix (EURO) *">
                  <Input
                    type="number"
                    min="0"
                    placeholder="Ex: 550"
                    value={form.p}
                    onChange={(e) => setForm({ ...form, p: e.target.value })}
                    className="h-8 text-sm"
                  />
                </Field>

                <Field label="Quantité en stock *">
                  <Input
                    type="number"
                    min="0"
                    placeholder="Ex: 25"
                    value={form.stock}
                    onChange={(e) => setForm({ ...form, stock: e.target.value })}
                    className="h-8 text-sm"
                  />
                </Field>
              </div>
            </div>

            {/* Pied compact */}
            <div className="flex items-center justify-end gap-2 pt-1">
              <Button type="button" variant="outline" size="sm" onClick={closeForm}>
                Annuler
              </Button>
              <Button size="sm" type="submit" disabled={saveMutation.isPending}>
                {editingId ? 'Enregistrer les modifications' : 'Ajouter au catalogue'}
              </Button>
            </div>
          </form>
        </Card>
      )}

      <Toolbar
        q={q}
        set={(v) => { setQ(v); setPage(1) }}
        button={
          <select
            value={catFilter}
            onChange={(e) => { setCatFilter(e.target.value); setPage(1) }}
            className="h-10 rounded-md border border-input bg-card px-3 text-xs"
          >
            <option value="">Toutes les catégories</option>
            {cats.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
        }
      />

      <Card className="overflow-visible border-border">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[720px] text-left text-sm">
            <thead className="bg-muted/50 text-[10px] uppercase text-muted-foreground">
              <tr>
                {['Produit', 'Référence', 'Catégorie', 'Prix', 'Stock', 'Statut', 'Actions'].map((x) => (
                  <th key={x} className="px-5 py-4">{x}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {isLoading && (
                <tr>
                  <td colSpan={7} className="px-5 py-8 text-center text-muted-foreground">
                    Chargement…
                  </td>
                </tr>
              )}
              {rows.map((p) => (
                <tr key={p.id} className="hover:bg-muted/30">
                  <td className="px-5 py-4">
                    <b>{p.n}</b>
                  </td>
                    <td className="px-5 py-4 font-mono text-xs text-muted-foreground">{p.sku}</td>
                    <td className="px-5 py-4 text-muted-foreground">{p.cat}</td>
                    <td className="px-5 py-4 font-bold">{p.p} €</td>
                    <td className="px-5 py-4">{p.stock}</td>
                    <td className="px-5 py-4"><Badge tone={TONES[p.status]}>{p.status}</Badge></td>
                    <td className="relative px-5 py-4">
                      <button
                        type="button"
                        onClick={() => setOpenMenuId(openMenuId === p.id ? null : p.id)}
                        className="rounded-lg p-1.5 hover:bg-muted"
                      >
                        <MoreHorizontal className="size-4 text-muted-foreground" />
                      </button>

                      {/* Petite liste déroulante Modifier / Supprimer */}
                      {openMenuId === p.id && (
                        <div className="absolute right-6 top-12 z-30 w-36 rounded-xl border border-border bg-card p-1.5 shadow-lg">
                          <button
                            type="button"
                            onClick={() => openEditForm(p)}
                            className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium text-foreground hover:bg-muted"
                          >
                            <Edit2 className="size-3.5 text-primary" /> Modifier
                          </button>
                          <button
                            type="button"
                            onClick={() => handleDelete(p.id)}
                            className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium text-red-600 hover:bg-red-50"
                          >
                            <Trash2 className="size-3.5" /> Supprimer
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
    </>
  )
}