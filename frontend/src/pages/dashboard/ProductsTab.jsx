import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { Edit2, MoreHorizontal, Plus, Trash2, X,PackagePlus } from 'lucide-react'
import { Button } from '../../components/ui/button'
import { Input } from '../../components/ui/input'
import { Card } from '../../components/ui/card'
import { Badge, Field, PageHeader, Toolbar } from '../../components/shared/CommonUI'
import { apiRequest, assetUrl } from '@/lib/api'
import { useAuth } from '@/lib/auth'

const EMPTY_FORM = {
  n: '', sku: '', cat: 'Mode', p: '', stock: '', statusOverride: 'auto',
  img: 'https://images.unsplash.com/photo-1523275335684-37898b6baf30?w=100&q=80',
}

const TONES = { Rupture: 'red', 'Stock faible': 'amber', 'En stock': 'green' }

const toUi = (x) => ({
  id: x.id, n: x.name, sku: x.sku, cat: x.category, p: x.price, stock: x.stock,
  statusOverride: x.status_override || 'auto', img: x.image_url, status: x.status,
})

export function ProductsTab() {
  const { user } = useAuth()
  const qc = useQueryClient()
  const key = ['products', user.id]

  const { data: items = [], isLoading } = useQuery({
    queryKey: key,
    queryFn: async () => (await apiRequest('/api/products')).map(toUi),
  })

  const [q, setQ] = useState('')
  const [catFilter, setCatFilter] = useState('Toutes les catégories')
  const [openMenuId, setOpenMenuId] = useState(null)
  const [isFormOpen, setIsFormOpen] = useState(false)
  const [editingId, setEditingId] = useState(null)
  const [form, setForm] = useState(EMPTY_FORM)
  const [imgFile, setImgFile] = useState(null)

  const closeForm = () => { setIsFormOpen(false); setEditingId(null); setImgFile(null) }

  const openCreateForm = () => {
    setEditingId(null); setImgFile(null); setForm(EMPTY_FORM); setIsFormOpen(true)
  }

  const openEditForm = (product) => {
    setOpenMenuId(null)
    setEditingId(product.id)
    setImgFile(null)
    setForm({
      n: product.n, sku: product.sku, cat: product.cat, p: String(product.p),
      stock: String(product.stock), statusOverride: product.statusOverride, img: product.img || '',
    })
    setIsFormOpen(true)
  }

  const saveMutation = useMutation({
    mutationFn: async () => {
      let image_url = form.img?.startsWith('blob:') ? null : form.img || null
      if (imgFile) {
        const fd = new FormData()
        fd.append('file', imgFile)
        image_url = (await apiRequest('/api/products/upload-image', { method: 'POST', body: fd })).url
      }
      const body = {
        name: form.n, sku: form.sku, category: form.cat,
        price: Number(form.p), stock: Number(form.stock),
        status_override: form.statusOverride === 'auto' ? null : form.statusOverride,
        image_url,
      }
      return editingId
        ? apiRequest(`/api/products/${editingId}`, { method: 'PUT', body })
        : apiRequest('/api/products', { method: 'POST', body })
    },
    onSuccess: () => {
      toast.success(editingId ? 'Produit mis à jour avec succès.' : 'Nouveau produit ajouté au catalogue.')
      qc.invalidateQueries({ queryKey: key })
      closeForm()
    },
    onError: (e) => toast.error(e.message),
  })

  const deleteMutation = useMutation({
    mutationFn: (id) => apiRequest(`/api/products/${id}`, { method: 'DELETE' }),
    onSuccess: () => { toast.success('Produit supprimé.'); qc.invalidateQueries({ queryKey: key }) },
    onError: (e) => toast.error(e.message),
  })

  const handleDelete = (id) => {
    setOpenMenuId(null)
    deleteMutation.mutate(id)
  }

  const handleSaveProduct = (e) => {
    e.preventDefault()
    if (!form.n.trim() || !form.sku.trim() || form.p === '' || form.stock === '') {
      return toast.error('Veuillez remplir tous les champs obligatoires.')
    }
    saveMutation.mutate()
  }

  const rows = items.filter((p) => {
    const matchesSearch =
      p.n.toLowerCase().includes(q.toLowerCase()) || p.sku.toLowerCase().includes(q.toLowerCase())
    const matchesCat = catFilter === 'Toutes les catégories' || p.cat === catFilter
    return matchesSearch && matchesCat
  })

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
            {/* Bloc 1 : Identification & Photo */}
            <div className="rounded-lg border border-border/80 bg-background/60 p-3">
              <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
                Fiche article & Visuel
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
                    <option value="Mode">Mode</option>
                    <option value="Accessoires">Accessoires</option>
                    <option value="Maison">Maison</option>
                    <option value="Chaussures">Chaussures</option>
                  </select>
                </Field>

                {/* Photo compacte + aperçu côte à côte */}
                <div className="sm:col-span-2 lg:col-span-3">
                  <Field label="Photo du produit">
                    <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
                      <label className="flex flex-1 cursor-pointer items-center justify-center gap-2.5 rounded-lg border-2 border-dashed border-primary/30 bg-primary/5 px-3 py-2.5 transition hover:border-primary hover:bg-primary/10">
                        <svg
                          xmlns="http://www.w3.org/2000/svg"
                          className="h-5 w-5 shrink-0 text-primary"
                          fill="none"
                          viewBox="0 0 24 24"
                          stroke="currentColor"
                        >
                          <path
                            strokeLinecap="round"
                            strokeLinejoin="round"
                            strokeWidth={2}
                            d="M7 16a4 4 0 01-.88-7.903A5.002 5.002 0 0115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12"
                          />
                        </svg>

                        <div className="text-left">
                          <p className="text-xs font-medium text-foreground">
                            Choisir une image
                          </p>
                          <p className="text-[11px] text-muted-foreground">
                            PNG, JPG ou WEBP (2 Mo max)
                          </p>
                        </div>

                        <input
                          type="file"
                          accept="image/*"
                          className="hidden"
                          onChange={(e) => {
                            const file = e.target.files?.[0]
                            if (!file) return
                            if (file.size > 2 * 1024 * 1024) return toast.error('Image trop lourde (2 Mo max).')
                            setImgFile(file)
                            setForm({ ...form, img: URL.createObjectURL(file) })
                          }}
                        />
                      </label>

                      {form.img && (
                        <img
                          src={assetUrl(form.img)}
                          alt="Aperçu produit"
                          className="h-14 w-14 shrink-0 rounded-lg border border-border object-cover shadow-xs"
                        />
                      )}
                    </div>
                  </Field>
                </div>
              </div>
            </div>

            {/* Bloc 2 : Prix, Stock & Statut */}
            <div className="rounded-lg border border-border/80 bg-muted/25 p-3">
              <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
                Prix, Stock & Statut
              </p>

              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                <Field label="Prix (DH) *">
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

                <Field label="Statut">
                  <select
                    value={form.statusOverride}
                    onChange={(e) => setForm({ ...form, statusOverride: e.target.value })}
                    className="h-8 w-full rounded-md border border-input bg-background px-2.5 text-sm text-foreground focus:border-primary focus:outline-none"
                  >
                    <option value="auto">Automatique (selon le stock)</option>
                    <option value="En stock">En stock</option>
                    <option value="Stock faible">Stock faible</option>
                    <option value="Rupture">Rupture</option>
                  </select>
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
        set={setQ}
        button={
          <select
            value={catFilter}
            onChange={(e) => setCatFilter(e.target.value)}
            className="h-10 rounded-md border border-input bg-card px-3 text-xs"
          >
            <option>Toutes les catégories</option>
            <option>Mode</option>
            <option>Accessoires</option>
            <option>Maison</option>
            <option>Chaussures</option>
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
                    <div className="flex items-center gap-3">
                      <img src={assetUrl(p.img)} alt={p.n} className="size-10 rounded-lg object-cover" />
                      <b>{p.n}</b>
                    </div>
                  </td>
                    <td className="px-5 py-4 font-mono text-xs text-muted-foreground">{p.sku}</td>
                    <td className="px-5 py-4 text-muted-foreground">{p.cat}</td>
                    <td className="px-5 py-4 font-bold">{p.p} DH</td>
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
    </>
  )
}