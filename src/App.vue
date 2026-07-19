<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  ArrowLeft, ArrowRight, BarChart3, Box, Check, ChevronDown, ChevronRight,
  CircleUserRound, ClipboardList, CreditCard, Heart, LayoutDashboard, LogOut,
  Menu, Minus, Package, Percent, Plus, Search, Settings, ShoppingBag, SlidersHorizontal,
  Sparkles, Star, Store, Tag, Trash2, Truck, UserRound, X
} from 'lucide-vue-next'

const api = async (path, options = {}) => {
  const token = localStorage.getItem('luma_token')
  const response = await fetch(`/api${path}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(options.headers || {})
    }
  })
  const body = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(body.detail || 'Что-то пошло не так')
  return body
}

const money = value => new Intl.NumberFormat('ru-RU').format(value) + ' ₽'
const products = ref([])
const categories = ref([])
const view = ref('home')
const loading = ref(true)
const search = ref('')
const category = ref('')
const room = ref('')
const material = ref('')
const sort = ref('popular')
const selectedProduct = ref(null)
const productVariant = ref('Стандарт')
const productPanel = ref('details')
const reviewData = ref({ summary: { count: 0, rating: null }, reviews: [], can_review: false, reason: '' })
const reviewsLoading = ref(false)
const reviewDraft = ref({ rating: 5, comment: '' })
const reviewError = ref('')
const cartOpen = ref(false)
const mobileMenu = ref(false)
const cart = ref(JSON.parse(localStorage.getItem('luma_cart') || '[]'))
const favorites = ref([])
const toast = ref('')
const authOpen = ref(false)
const authMode = ref('login')
const authForm = ref({ name: '', email: 'anna@example.com', password: 'demo123' })
const authError = ref('')
const user = ref(JSON.parse(localStorage.getItem('luma_user') || 'null'))
const accountOrders = ref([])
const checkoutOpen = ref(false)
const checkoutStep = ref(1)
const checkoutForm = ref({
  customer_name: 'Анна Морозова', email: 'anna@example.com', phone: '+7 999 123-45-67',
  address: 'Москва, ул. Ясная, 14, кв. 8', delivery: 'Курьером', payment: 'Тестовая карта'
})
const promoInput = ref('')
const promo = ref(null)
const promoError = ref('')
const orderResult = ref(null)

const adminTab = ref('dashboard')
const adminProducts = ref([])
const adminOrders = ref([])
const adminPromos = ref([])
const analytics = ref(null)
const adminSearch = ref('')
const productEditor = ref(null)
const productDraft = ref({})

const filteredProducts = computed(() => {
  let result = [...products.value]
  if (search.value) {
    const needle = search.value.toLowerCase()
    result = result.filter(p => `${p.name} ${p.description} ${p.category}`.toLowerCase().includes(needle))
  }
  if (category.value === 'soft') result = result.filter(p => ['sofas', 'chairs'].includes(p.category_slug))
  else if (category.value) result = result.filter(p => p.category_slug === category.value)
  if (room.value) result = result.filter(p => p.room === room.value)
  if (material.value) result = result.filter(p => p.material === material.value)
  if (sort.value === 'price_asc') result.sort((a, b) => a.price - b.price)
  if (sort.value === 'price_desc') result.sort((a, b) => b.price - a.price)
  if (sort.value === 'new') result.sort((a, b) => b.id - a.id)
  return result
})
const catalogTitle = computed(() => {
  if (category.value === 'soft') return 'Мягкая мебель'
  return categories.value.find(item => item.slug === category.value)?.name || 'Каталог мебели'
})
const softFurnitureCount = computed(() => categories.value
  .filter(item => ['sofas', 'chairs'].includes(item.slug))
  .reduce((sum, item) => sum + item.count, 0))
const cartCount = computed(() => cart.value.reduce((sum, item) => sum + item.quantity, 0))
const subtotal = computed(() => cart.value.reduce((sum, item) => sum + item.price * item.quantity, 0))
const discount = computed(() => promo.value?.amount || 0)
const deliveryCost = computed(() => subtotal.value >= 100000 ? 0 : 1490)
const total = computed(() => subtotal.value - discount.value + deliveryCost.value)
const rooms = computed(() => [...new Set(products.value.map(p => p.room))])
const materials = computed(() => [...new Set(products.value.map(p => p.material))])
const visibleAdminProducts = computed(() => {
  const q = adminSearch.value.toLowerCase()
  return adminProducts.value.filter(p => `${p.name} ${p.sku} ${p.category}`.toLowerCase().includes(q))
})
const maxChart = computed(() => Math.max(...(analytics.value?.series?.map(x => x.value) || [1])))

watch(cart, value => localStorage.setItem('luma_cart', JSON.stringify(value)), { deep: true })
watch(view, () => { window.scrollTo({ top: 0, behavior: 'smooth' }); mobileMenu.value = false })

const announce = message => {
  toast.value = message
  setTimeout(() => { if (toast.value === message) toast.value = '' }, 2800)
}

async function loadStore() {
  loading.value = true
  try {
    ;[products.value, categories.value] = await Promise.all([api('/products'), api('/categories')])
  } catch (e) {
    announce(e.message)
  } finally {
    loading.value = false
  }
}

function routeUrl(next, selectedCategory = '') {
  return next === 'catalog' && selectedCategory
    ? `#/catalog/${selectedCategory}`
    : `#/${next}`
}

function go(next, selectedCategory = '') {
  if (next === 'catalog') category.value = selectedCategory
  view.value = next
  selectedProduct.value = null
  const nextUrl = routeUrl(next, selectedCategory)
  if (window.location.hash !== nextUrl) window.history.pushState({}, '', nextUrl)
  if (next === 'catalog') setTimeout(() => document.querySelector('.catalog-page')?.scrollIntoView(), 0)
  if (next === 'account') loadAccount()
  if (next === 'admin') loadAdmin()
}

function browseCategory(slug) {
  go('catalog', slug)
}

function selectCategory(slug) {
  category.value = slug
  window.history.pushState({}, '', routeUrl('catalog', slug))
}

function syncRoute() {
  const [page = 'home', routeCategory = ''] = window.location.hash.replace(/^#\/?/, '').split('/')
  const allowedViews = ['home', 'catalog', 'about', 'account', 'admin']
  if (!allowedViews.includes(page)) return
  view.value = page
  if (page === 'catalog') category.value = routeCategory
}

function replaceBrokenImage(event) {
  event.target.onerror = null
  event.target.src = 'https://images.unsplash.com/photo-1567538096630-e0c55bd6374c?auto=format&fit=crop&w=1200&q=88'
}

async function openProduct(product) {
  selectedProduct.value = product
  productVariant.value = product.variants?.[0]?.value || 'Стандарт'
  productPanel.value = 'details'
  reviewDraft.value = { rating: 5, comment: '' }
  reviewError.value = ''
  await loadReviews(product)
}

async function loadReviews(product = selectedProduct.value) {
  if (!product) return
  reviewsLoading.value = true
  try {
    reviewData.value = await api(`/products/${product.id}/reviews`)
  } catch (e) {
    announce(e.message)
  } finally {
    reviewsLoading.value = false
  }
}

function reviewWord(count) {
  const lastTwo = count % 100
  const last = count % 10
  if (lastTwo >= 11 && lastTwo <= 19) return 'отзывов'
  if (last === 1) return 'отзыв'
  if (last >= 2 && last <= 4) return 'отзыва'
  return 'отзывов'
}

async function submitReview() {
  reviewError.value = ''
  try {
    await api(`/products/${selectedProduct.value.id}/reviews`, {
      method: 'POST',
      body: JSON.stringify(reviewDraft.value)
    })
    reviewDraft.value = { rating: 5, comment: '' }
    await Promise.all([loadReviews(), loadStore()])
    announce('Спасибо! Ваш отзыв опубликован')
  } catch (e) {
    reviewError.value = e.message
  }
}

function addToCart(product, close = false) {
  const key = `${product.id}-${productVariant.value}`
  const existing = cart.value.find(item => item.key === key)
  if (existing) existing.quantity++
  else cart.value.push({
    key, product_id: product.id, name: product.name, price: product.price, image: product.image,
    variant: productVariant.value, quantity: 1, stock: product.stock
  })
  announce(`${product.name} добавлен в корзину`)
  if (close) selectedProduct.value = null
}

function changeQty(item, delta) {
  item.quantity = Math.max(1, Math.min(item.stock, item.quantity + delta))
}
function removeCart(key) {
  cart.value = cart.value.filter(item => item.key !== key)
}
function toggleFavorite(id) {
  favorites.value = favorites.value.includes(id) ? favorites.value.filter(x => x !== id) : [...favorites.value, id]
}

async function authenticate() {
  authError.value = ''
  try {
    const endpoint = authMode.value === 'login' ? '/auth/login' : '/auth/register'
    const result = await api(endpoint, { method: 'POST', body: JSON.stringify(authForm.value) })
    localStorage.setItem('luma_token', result.token)
    localStorage.setItem('luma_user', JSON.stringify(result.user))
    user.value = result.user
    authOpen.value = false
    if (selectedProduct.value) await loadReviews()
    announce(`Рады видеть, ${result.user.name.split(' ')[0]}`)
  } catch (e) {
    authError.value = e.message
  }
}
function logout() {
  localStorage.removeItem('luma_token')
  localStorage.removeItem('luma_user')
  user.value = null
  view.value = 'home'
  announce('Вы вышли из аккаунта')
}
function openAccount() {
  if (!user.value) authOpen.value = true
  else go(user.value.role === 'admin' ? 'admin' : 'account')
}

async function loadAccount() {
  if (!user.value) return
  try { accountOrders.value = await api('/orders/my') } catch (e) { announce(e.message) }
}

async function applyPromo() {
  promoError.value = ''
  try {
    promo.value = await api('/promos/validate', {
      method: 'POST', body: JSON.stringify({ code: promoInput.value, subtotal: subtotal.value })
    })
    announce(`Скидка ${promo.value.discount}% применена`)
  } catch (e) {
    promo.value = null
    promoError.value = e.message
  }
}

function startCheckout() {
  cartOpen.value = false
  checkoutOpen.value = true
  checkoutStep.value = 1
  orderResult.value = null
  if (user.value) {
    checkoutForm.value.customer_name = user.value.name
    checkoutForm.value.email = user.value.email
  }
}

async function submitOrder() {
  try {
    orderResult.value = await api('/orders', {
      method: 'POST',
      body: JSON.stringify({
        ...checkoutForm.value,
        promo_code: promo.value?.code,
        items: cart.value.map(({ product_id, quantity, variant }) => ({ product_id, quantity, variant }))
      })
    })
    cart.value = []
    promo.value = null
    checkoutStep.value = 3
    loadStore()
  } catch (e) { announce(e.message) }
}

async function adminLogin() {
  authMode.value = 'login'
  authForm.value = { name: '', email: 'admin@luma.ru', password: 'admin123' }
  await authenticate()
  if (user.value?.role === 'admin') go('admin')
}

async function loadAdmin() {
  if (user.value?.role !== 'admin') return
  try {
    ;[analytics.value, adminProducts.value, adminOrders.value, adminPromos.value] = await Promise.all([
      api('/admin/analytics'),
      api('/products?include_inactive=true'),
      api('/admin/orders'),
      api('/admin/promos')
    ])
  } catch (e) { announce(e.message) }
}

async function setOrderStatus(order, status) {
  try {
    await api(`/admin/orders/${order.id}/status`, { method: 'PATCH', body: JSON.stringify({ status }) })
    order.status = status
    announce(`Заказ ${order.public_id}: ${status}`)
  } catch (e) { announce(e.message) }
}

function editProduct(product = null) {
  productEditor.value = product || { id: null }
  productDraft.value = product ? { ...product } : {
    name: '', category_id: categories.value[0]?.id, description: '', price: 0, old_price: null,
    stock: 0, sku: '', image: 'https://images.unsplash.com/photo-1556228453-efd6c1ff04f6?auto=format&fit=crop&w=1400&q=85',
    badge: 'New', color: 'Натуральный', material: 'Дерево', room: 'Гостиная', active: true
  }
}
async function saveProduct() {
  try {
    const editing = !!productDraft.value.id
    await api(editing ? `/admin/products/${productDraft.value.id}` : '/admin/products', {
      method: editing ? 'PUT' : 'POST',
      body: JSON.stringify(productDraft.value)
    })
    productEditor.value = null
    await Promise.all([loadStore(), loadAdmin()])
    announce(editing ? 'Товар обновлён' : 'Товар добавлен')
  } catch (e) { announce(e.message) }
}

onMounted(() => {
  syncRoute()
  window.addEventListener('popstate', syncRoute)
  loadStore()
})
onBeforeUnmount(() => window.removeEventListener('popstate', syncRoute))
</script>

<template>
  <div class="app" :class="{ 'admin-mode': view === 'admin' }">
    <div class="announcement" v-if="view !== 'admin'">
      <span>Бесплатная доставка от 100 000 ₽</span>
      <span class="announcement-sep">•</span>
      <span>Промокод WELCOME10 на первый заказ</span>
    </div>

    <header class="site-header" v-if="view !== 'admin'">
      <button class="icon-button mobile-only" aria-label="Открыть меню" @click="mobileMenu = !mobileMenu"><Menu :size="22" /></button>
      <button class="logo" @click="go('home')">LŪMA<span>interior</span></button>
      <nav :class="{ open: mobileMenu }">
        <button :class="{ active: view === 'catalog' && !category }" @click="go('catalog')">Каталог</button>
        <button :class="{ active: view === 'catalog' && category === 'soft' }" @click="browseCategory('soft')">Мягкая мебель</button>
        <button :class="{ active: view === 'catalog' && category === 'tables' }" @click="browseCategory('tables')">Столы</button>
        <button :class="{ active: view === 'catalog' && category === 'lighting' }" @click="browseCategory('lighting')">Свет</button>
        <button @click="go('about')">О бренде</button>
      </nav>
      <div class="header-actions">
        <button class="icon-button search-toggle" aria-label="Поиск" @click="go('catalog')"><Search :size="20" /></button>
        <button class="icon-button" aria-label="Личный кабинет" @click="openAccount"><UserRound :size="20" /></button>
        <button class="icon-button bag-button" aria-label="Корзина" @click="cartOpen = true">
          <ShoppingBag :size="20" /><b v-if="cartCount">{{ cartCount }}</b>
        </button>
      </div>
    </header>

    <main v-if="view === 'home'">
      <section class="hero">
        <img src="https://images.unsplash.com/photo-1600210492486-724fe5c67fb0?auto=format&fit=crop&w=2200&q=90" alt="Светлая гостиная LŪMA">
        <div class="hero-shade"></div>
        <div class="hero-content">
          <div class="eyebrow light">Новая коллекция · 2026</div>
          <h1>Дом, в котором<br>легко быть собой</h1>
          <p>Мебель и свет с тихим характером.<br>Сделано, чтобы оставаться надолго.</p>
          <button class="hero-cta" @click="go('catalog')">Смотреть коллекцию <ArrowRight :size="17" /></button>
        </div>
        <div class="hero-note">
          <span>01</span><div></div><span>Коллекция «Тихая форма»</span>
        </div>
      </section>

      <section class="editorial intro-section">
        <div>
          <span class="eyebrow">Философия LŪMA</span>
          <h2>Красота повседневности —<br>в простых вещах</h2>
        </div>
        <div>
          <p>Мы создаём мебель, которая не требует внимания, но меняет ощущение дома. Чистые линии, честные материалы и тактильные фактуры.</p>
          <button class="text-link" @click="go('about')">Узнать о нас <ArrowRight :size="16" /></button>
        </div>
      </section>

      <section class="category-grid section-pad">
        <button class="category-tile tile-large" @click="browseCategory('sofas')">
          <img src="https://images.unsplash.com/photo-1555041469-a586c61ea9bc?auto=format&fit=crop&w=1300&q=85" alt="Диваны">
          <span>Диваны <small>12 моделей</small></span>
          <i><ArrowRight :size="20" /></i>
        </button>
        <button class="category-tile" @click="browseCategory('chairs')">
          <img src="https://images.unsplash.com/photo-1567538096630-e0c55bd6374c?auto=format&fit=crop&w=1200&q=88" alt="Кресла" @error="replaceBrokenImage">
          <span>Кресла <small>18 моделей</small></span>
          <i><ArrowRight :size="20" /></i>
        </button>
        <button class="category-tile tile-wide" @click="browseCategory('tables')">
          <img src="https://images.unsplash.com/photo-1615874694520-474822394e73?auto=format&fit=crop&w=1300&q=85" alt="Столы">
          <span>Столы <small>16 моделей</small></span>
          <i><ArrowRight :size="20" /></i>
        </button>
      </section>

      <section class="featured section-pad">
        <div class="section-title">
          <div><span class="eyebrow">Выбор дизайнеров</span><h2>Предметы с характером</h2></div>
          <button class="text-link" @click="go('catalog')">Смотреть всё <ArrowRight :size="16" /></button>
        </div>
        <div class="product-grid">
          <article class="product-card" v-for="product in products.slice(0, 4)" :key="product.id">
            <div class="product-image" role="button" tabindex="0" @click="openProduct(product)" @keydown.enter="openProduct(product)">
              <img :src="product.image" :alt="product.name">
              <span v-if="product.badge">{{ product.badge }}</span>
              <button class="favorite" :aria-label="favorites.includes(product.id) ? 'Убрать из избранного' : 'Добавить в избранное'" @click.stop="toggleFavorite(product.id)"><Heart :size="18" :fill="favorites.includes(product.id) ? 'currentColor' : 'none'" /></button>
            </div>
            <div class="product-info">
              <div><h3>{{ product.name }}</h3><p>{{ product.category }} · {{ product.material }}</p></div>
              <div class="product-price"><b>{{ money(product.price) }}</b><s v-if="product.old_price">{{ money(product.old_price) }}</s></div>
            </div>
          </article>
        </div>
      </section>

      <section class="story-banner">
        <img src="https://images.unsplash.com/photo-1524758631624-e2822e304c36?auto=format&fit=crop&w=1800&q=85" alt="Мастерская LŪMA">
        <div class="story-card">
          <span class="eyebrow">Сделано ответственно</span>
          <h2>Из мастерской —<br>прямо к вам домой</h2>
          <p>Работаем с локальными производствами и выбираем материалы, которые красиво стареют.</p>
          <button class="text-link">Как мы создаём мебель <ArrowRight :size="16" /></button>
        </div>
      </section>

      <section class="benefits section-pad">
        <div><Truck :size="25" /><h3>Доставим бережно</h3><p>По Москве и области — своей службой. По России — проверенными партнёрами.</p></div>
        <div><Sparkles :size="25" /><h3>Поможем с выбором</h3><p>Дизайнер проконсультирует по материалам, цвету и сочетаниям.</p></div>
        <div><Package :size="25" /><h3>Соберём на месте</h3><p>Поднимем, соберём и заберём всю упаковку с собой.</p></div>
      </section>
    </main>

    <main v-else-if="view === 'catalog'" class="catalog-page section-pad">
      <div class="catalog-head">
        <span class="eyebrow">Коллекция LŪMA</span>
        <h1>{{ catalogTitle }}</h1>
        <p>Предметы, которые создают пространство для вашей жизни.</p>
      </div>
      <div class="catalog-toolbar">
        <div class="search-field"><Search :size="18" /><input v-model="search" placeholder="Найти по названию или категории"></div>
        <div class="filters">
          <label><span>Комната</span><select v-model="room"><option value="">Все</option><option v-for="item in rooms">{{ item }}</option></select><ChevronDown :size="15" /></label>
          <label><span>Материал</span><select v-model="material"><option value="">Все</option><option v-for="item in materials">{{ item }}</option></select><ChevronDown :size="15" /></label>
          <label><SlidersHorizontal :size="16" /><select v-model="sort"><option value="popular">Сначала популярные</option><option value="new">Сначала новые</option><option value="price_asc">Сначала дешевле</option><option value="price_desc">Сначала дороже</option></select><ChevronDown :size="15" /></label>
        </div>
      </div>
      <div class="category-pills">
        <button :class="{ active: !category }" @click="selectCategory('')">Все <span>{{ products.length }}</span></button>
        <button :class="{ active: category === 'soft' }" @click="selectCategory('soft')">Мягкая мебель <span>{{ softFurnitureCount }}</span></button>
        <button v-for="item in categories" :class="{ active: category === item.slug }" @click="selectCategory(item.slug)">{{ item.name }} <span>{{ item.count }}</span></button>
      </div>
      <div class="catalog-meta"><span>Найдено {{ filteredProducts.length }} товаров</span><button v-if="search || category || room || material" @click="search='';category='';room='';material=''">Сбросить фильтры <X :size="14" /></button></div>
      <div class="product-grid catalog-products">
        <article class="product-card" v-for="product in filteredProducts" :key="product.id">
          <div class="product-image" role="button" tabindex="0" @click="openProduct(product)" @keydown.enter="openProduct(product)">
            <img :src="product.image" :alt="product.name">
            <span v-if="product.badge">{{ product.badge }}</span>
            <button class="favorite" :aria-label="favorites.includes(product.id) ? 'Убрать из избранного' : 'Добавить в избранное'" @click.stop="toggleFavorite(product.id)"><Heart :size="18" :fill="favorites.includes(product.id) ? 'currentColor' : 'none'" /></button>
            <button class="quick-add" @click.stop="addToCart(product)">В корзину <Plus :size="16" /></button>
          </div>
          <div class="product-info">
            <div><h3>{{ product.name }}</h3><p>{{ product.category }} · {{ product.material }}</p></div>
            <div class="product-price"><b>{{ money(product.price) }}</b><s v-if="product.old_price">{{ money(product.old_price) }}</s></div>
          </div>
        </article>
      </div>
      <div class="empty-state" v-if="!filteredProducts.length"><Search :size="30" /><h3>Ничего не нашли</h3><p>Попробуйте изменить запрос или сбросить фильтры.</p></div>
    </main>

    <main v-else-if="view === 'about'" class="about-page">
      <section class="about-hero">
        <img src="https://images.unsplash.com/photo-1497366811353-6870744d04b2?auto=format&fit=crop&w=1800&q=85" alt="Студия LŪMA">
        <div><span class="eyebrow light">Наша история</span><h1>Тише. Медленнее.<br>Ближе к дому.</h1></div>
      </section>
      <section class="editorial about-copy">
        <h2>Мы верим, что хороший интерьер не демонстрирует статус — он даёт опору.</h2>
        <div><p>LŪMA появилась в 2018 году как небольшая студия предметного дизайна. Сегодня мы по-прежнему проектируем каждый предмет в Москве и производим небольшими сериями.</p><p>В коллекциях нет случайных вещей: каждая форма проходит путь от десятков эскизов до испытаний в настоящем доме.</p></div>
      </section>
      <section class="numbers section-pad"><div><b>8</b><span>лет создаём<br>мебель</span></div><div><b>4 800</b><span>домов стали<br>уютнее</span></div><div><b>86%</b><span>локальных<br>материалов</span></div></section>
    </main>

    <main v-else-if="view === 'account'" class="account-page section-pad">
      <div class="account-head"><div><span class="eyebrow">Личный кабинет</span><h1>Здравствуйте, {{ user?.name?.split(' ')[0] }}</h1></div><button class="outline-button" @click="logout"><LogOut :size="16" /> Выйти</button></div>
      <div class="account-layout">
        <aside><button class="active"><ClipboardList :size="18" /> Мои заказы</button><button><CircleUserRound :size="18" /> Профиль</button><button><Heart :size="18" /> Избранное <span>{{ favorites.length }}</span></button></aside>
        <section>
          <div class="section-title compact"><div><h2>История заказов</h2><p>{{ accountOrders.length }} заказа за всё время</p></div></div>
          <article class="order-card" v-for="order in accountOrders" :key="order.id">
            <header><div><b>Заказ {{ order.public_id }}</b><span>{{ new Date(order.created_at).toLocaleDateString('ru-RU') }}</span></div><em :class="order.status === 'Доставлен' ? 'success' : ''">{{ order.status }}</em></header>
            <div class="order-items">
              <div v-for="item in order.items"><span>{{ item.name }} <small>× {{ item.quantity }}</small></span><b>{{ money(item.price * item.quantity) }}</b></div>
            </div>
            <footer><span>{{ order.delivery }} · {{ order.address }}</span><b>{{ money(order.total) }}</b></footer>
          </article>
        </section>
      </div>
    </main>

    <main v-else-if="view === 'admin'" class="admin-shell">
      <aside class="admin-sidebar">
        <button class="logo admin-logo" @click="go('home')">LŪMA<span>admin</span></button>
        <nav>
          <small>УПРАВЛЕНИЕ</small>
          <button :class="{active:adminTab==='dashboard'}" @click="adminTab='dashboard'"><LayoutDashboard :size="19" /> Обзор</button>
          <button :class="{active:adminTab==='orders'}" @click="adminTab='orders'"><ClipboardList :size="19" /> Заказы <b>{{ adminOrders.filter(o => !['Доставлен','Отменён'].includes(o.status)).length }}</b></button>
          <button :class="{active:adminTab==='products'}" @click="adminTab='products'"><Box :size="19" /> Товары</button>
          <button :class="{active:adminTab==='promos'}" @click="adminTab='promos'"><Percent :size="19" /> Промокоды</button>
          <small>МАГАЗИН</small>
          <button @click="go('home')"><Store :size="19" /> Перейти на сайт</button>
          <button><Settings :size="19" /> Настройки</button>
        </nav>
        <div class="admin-user"><span>АМ</span><div><b>{{ user?.name }}</b><small>{{ user?.email }}</small></div><button @click="logout"><LogOut :size="17" /></button></div>
      </aside>
      <section class="admin-main">
        <header class="admin-topbar">
          <div><h1>{{ {dashboard:'Обзор',orders:'Заказы',products:'Товары',promos:'Промокоды'}[adminTab] }}</h1><p>{{ new Date().toLocaleDateString('ru-RU', { weekday:'long', day:'numeric', month:'long' }) }}</p></div>
          <div><button class="admin-icon"><Search :size="19" /></button><button class="admin-icon"><span class="notification-dot"></span><ClipboardList :size="19" /></button></div>
        </header>

        <div v-if="adminTab === 'dashboard' && analytics" class="admin-content dashboard">
          <div class="metric-grid">
            <article><span>Выручка</span><b>{{ money(analytics.summary.revenue) }}</b><small class="up">↗ 18,4% к прошлой неделе</small><i class="metric-icon green"><CreditCard :size="20" /></i></article>
            <article><span>Заказы</span><b>{{ analytics.summary.orders_count }}</b><small class="up">↗ 12,1% к прошлой неделе</small><i class="metric-icon beige"><ShoppingBag :size="20" /></i></article>
            <article><span>Средний чек</span><b>{{ money(Math.round(analytics.summary.avg_order)) }}</b><small>За текущую неделю</small><i class="metric-icon blue"><BarChart3 :size="20" /></i></article>
            <article><span>Клиенты</span><b>{{ analytics.summary.customers }}</b><small class="up">↗ Новые покупатели</small><i class="metric-icon mauve"><UserRound :size="20" /></i></article>
          </div>
          <div class="dashboard-grid">
            <article class="panel sales-chart">
              <header><div><h3>Продажи</h3><p>Динамика за последние 7 дней</p></div><button>7 дней <ChevronDown :size="14" /></button></header>
              <div class="chart">
                <div class="chart-lines"><i></i><i></i><i></i><i></i></div>
                <div class="bars">
                  <div v-for="point in analytics.series"><span :style="{height: Math.max(12, point.value/maxChart*150)+'px'}"><em>{{ money(point.value) }}</em></span><small>{{ point.label }}</small></div>
                </div>
              </div>
            </article>
            <article class="panel recent-orders">
              <header><div><h3>Последние заказы</h3><p>Требуют внимания</p></div><button class="link" @click="adminTab='orders'">Все заказы <ChevronRight :size="15" /></button></header>
              <div class="mini-order" v-for="order in adminOrders.slice(0,4)">
                <span class="order-avatar">{{ order.customer_name.split(' ').map(x=>x[0]).join('').slice(0,2) }}</span>
                <div><b>{{ order.public_id }}</b><small>{{ order.customer_name }}</small></div>
                <em>{{ order.status }}</em><strong>{{ money(order.total) }}</strong>
              </div>
            </article>
            <article class="panel top-products">
              <header><div><h3>Лидеры продаж</h3><p>По выручке</p></div></header>
              <div v-for="(item,index) in analytics.top_products"><span>{{ index+1 }}</span><div><b>{{ item.name }}</b><small>{{ item.quantity }} шт.</small></div><strong>{{ money(item.revenue) }}</strong></div>
            </article>
            <article class="panel low-stock">
              <header><div><h3>Низкие остатки</h3><p>Пора пополнить склад</p></div><b>{{ analytics.low_stock.length }}</b></header>
              <div v-for="item in analytics.low_stock"><span><Box :size="17" /></span><div><b>{{ item.name }}</b><small>{{ item.sku }}</small></div><em>{{ item.stock }} шт.</em></div>
            </article>
          </div>
        </div>

        <div v-else-if="adminTab === 'orders'" class="admin-content">
          <div class="admin-table-card">
            <div class="table-toolbar"><div class="admin-search"><Search :size="17" /><input placeholder="Найти заказ"></div><button class="outline-button"><SlidersHorizontal :size="16" /> Фильтры</button></div>
            <div class="admin-table orders-table">
              <div class="tr th"><span>ЗАКАЗ</span><span>КЛИЕНТ</span><span>ДАТА</span><span>СТАТУС</span><span>СУММА</span></div>
              <div class="tr" v-for="order in adminOrders">
                <span><b>{{ order.public_id }}</b><small>{{ order.items.length }} поз.</small></span>
                <span><b>{{ order.customer_name }}</b><small>{{ order.email }}</small></span>
                <span>{{ new Date(order.created_at).toLocaleDateString('ru-RU') }}</span>
                <span><select class="status-select" v-model="order.status" @change="setOrderStatus(order, order.status)"><option v-for="status in ['Новый','Оплачен','В сборке','В пути','Доставлен','Отменён']">{{ status }}</option></select></span>
                <span><b>{{ money(order.total) }}</b></span>
              </div>
            </div>
          </div>
        </div>

        <div v-else-if="adminTab === 'products'" class="admin-content">
          <div class="content-actions"><div class="admin-search"><Search :size="17" /><input v-model="adminSearch" placeholder="Название, артикул или категория"></div><button class="button dark small" @click="editProduct()"><Plus :size="17" /> Добавить товар</button></div>
          <div class="admin-table-card">
            <div class="admin-table products-table">
              <div class="tr th"><span>ТОВАР</span><span>КАТЕГОРИЯ</span><span>ЦЕНА</span><span>ОСТАТОК</span><span>СТАТУС</span><span></span></div>
              <div class="tr" v-for="product in visibleAdminProducts">
                <span class="product-cell"><img :src="product.image"><span><b>{{ product.name }}</b><small>{{ product.sku }}</small></span></span>
                <span>{{ product.category }}</span><span><b>{{ money(product.price) }}</b></span>
                <span><em :class="{danger:product.stock<=3}">{{ product.stock }} шт.</em></span>
                <span><i class="active-dot"></i>{{ product.active ? 'Активен' : 'Скрыт' }}</span>
                <span><button class="more-button" @click="editProduct(product)">•••</button></span>
              </div>
            </div>
          </div>
        </div>

        <div v-else-if="adminTab === 'promos'" class="admin-content">
          <div class="promo-admin-grid">
            <article v-for="item in adminPromos"><div class="promo-icon"><Tag :size="22" /></div><div><small>ПРОМОКОД</small><h3>{{ item.code }}</h3><p>Скидка {{ item.discount }}% от {{ money(item.min_amount) }}</p></div><div><b>{{ item.uses }}</b><small>использований</small></div><em>{{ item.active ? 'Активен' : 'Выключен' }}</em></article>
          </div>
        </div>
      </section>
    </main>

    <footer class="site-footer" v-if="view !== 'admin'">
      <div class="footer-main">
        <div><button class="logo footer-logo" @click="go('home')">LŪMA<span>interior</span></button><p>Мебель для спокойной жизни.<br>Москва · с 2018 года</p></div>
        <div><b>Покупателям</b><button @click="go('catalog')">Каталог</button><button>Доставка и оплата</button><button>Возврат</button></div>
        <div><b>О компании</b><button @click="go('about')">О бренде</button><button>Материалы</button><button>Контакты</button></div>
        <div class="subscribe"><b>Письма о красивом</b><p>Новые коллекции, истории и редкие скидки.</p><label><input placeholder="Ваш email"><button><ArrowRight :size="18" /></button></label></div>
      </div>
      <div class="footer-bottom"><span>© 2026 LŪMA Interior</span><span>Политика конфиденциальности</span><button v-if="!user?.role" @click="adminLogin">Демо-вход для администратора</button></div>
    </footer>

    <Transition name="fade">
      <div v-if="selectedProduct" class="modal-backdrop" @click.self="selectedProduct = null">
        <article class="product-modal">
          <button class="modal-close" aria-label="Закрыть карточку товара" @click="selectedProduct = null"><X :size="20" /></button>
          <div class="product-modal-image"><img :src="selectedProduct.image"><span v-if="selectedProduct.badge">{{ selectedProduct.badge }}</span></div>
          <div class="product-modal-content">
            <template v-if="productPanel === 'details'">
              <div class="eyebrow">{{ selectedProduct.category }} · {{ selectedProduct.sku }}</div>
              <h2>{{ selectedProduct.name }}</h2>
              <button class="rating rating-link" @click="productPanel = 'reviews'">
                <Star :size="15" fill="currentColor" />
                <b>{{ reviewData.summary.rating || selectedProduct.rating }}</b>
                <span v-if="reviewData.summary.count">{{ reviewData.summary.count }} {{ reviewWord(reviewData.summary.count) }}</span>
                <span v-else>Пока нет отзывов</span>
                <ChevronRight :size="15" />
              </button>
              <p>{{ selectedProduct.description }}</p>
              <div class="price-large">{{ money(selectedProduct.price) }} <s v-if="selectedProduct.old_price">{{ money(selectedProduct.old_price) }}</s></div>
              <div class="variant-block"><label>Размер</label><div><button v-for="variant in selectedProduct.variants" :class="{active:productVariant===variant.value}" @click="productVariant=variant.value">{{ variant.value }} <small v-if="variant.price_delta">+{{ money(variant.price_delta) }}</small></button></div></div>
              <div class="specs"><span><small>Материал</small>{{ selectedProduct.material }}</span><span><small>Цвет</small>{{ selectedProduct.color }}</span><span><small>Наличие</small>{{ selectedProduct.stock }} шт.</span></div>
              <button class="button dark full" @click="addToCart(selectedProduct, true)">Добавить в корзину <span>{{ money(selectedProduct.price) }}</span></button>
              <div class="delivery-note"><Truck :size="18" /><span><b>Доставка за 3–5 дней</b><small>Сборка и подъём включены от 100 000 ₽</small></span></div>
            </template>

            <template v-else>
              <button class="back-link reviews-back" @click="productPanel = 'details'"><ArrowLeft :size="16" /> О товаре</button>
              <div class="eyebrow">{{ selectedProduct.name }} · отзывы</div>
              <h2>Отзывы</h2>
              <div class="reviews-summary">
                <strong>{{ reviewData.summary.rating || '—' }}</strong>
                <div>
                  <span class="review-stars">
                    <Star v-for="star in 5" :key="star" :size="16" :fill="star <= Math.round(reviewData.summary.rating || 0) ? 'currentColor' : 'none'" />
                  </span>
                  <small>{{ reviewData.summary.count }} {{ reviewWord(reviewData.summary.count) }}</small>
                </div>
              </div>

              <form v-if="reviewData.can_review" class="review-form" @submit.prevent="submitReview">
                <h3>Расскажите о покупке</h3>
                <p>Ваш отзыв поможет другим покупателям сделать выбор.</p>
                <label>Ваша оценка</label>
                <div class="review-rating-input">
                  <button v-for="star in 5" :key="star" type="button" :aria-label="`${star} из 5`" @click="reviewDraft.rating = star">
                    <Star :size="23" :fill="star <= reviewDraft.rating ? 'currentColor' : 'none'" />
                  </button>
                </div>
                <textarea v-model="reviewDraft.comment" minlength="10" maxlength="1000" required placeholder="Что вам понравилось? Как товар выглядит в интерьере?"></textarea>
                <div v-if="reviewError" class="form-error">{{ reviewError }}</div>
                <button class="button dark full">Опубликовать отзыв</button>
              </form>
              <div v-else class="review-access-note">
                <Check v-if="reviewData.existing_review" :size="19" />
                <ShoppingBag v-else :size="19" />
                <div><b>{{ reviewData.reason }}</b><span v-if="!user">Отзывы могут оставлять только авторизованные покупатели.</span><span v-else-if="!reviewData.existing_review">Мы откроем форму после получения заказа.</span></div>
                <button v-if="!user" class="text-link" @click="authOpen = true">Войти</button>
              </div>

              <div class="reviews-list" :class="{ loading: reviewsLoading }">
                <article v-for="review in reviewData.reviews" :key="review.id">
                  <header><div><b>{{ review.user_name }}</b><span v-if="review.verified_purchase"><Check :size="12" /> Покупка подтверждена</span></div><time>{{ new Date(review.created_at).toLocaleDateString('ru-RU') }}</time></header>
                  <div class="review-stars"><Star v-for="star in 5" :key="star" :size="13" :fill="star <= review.rating ? 'currentColor' : 'none'" /></div>
                  <p>{{ review.comment }}</p>
                </article>
                <div v-if="!reviewsLoading && !reviewData.reviews.length" class="reviews-empty"><Star :size="24" /><b>Отзывов пока нет</b><span>Станьте первым, кто поделится впечатлением.</span></div>
              </div>
            </template>
          </div>
        </article>
      </div>
    </Transition>

    <Transition name="drawer">
      <div v-if="cartOpen" class="drawer-backdrop" @click.self="cartOpen = false">
        <aside class="cart-drawer">
          <header><div><span class="eyebrow">Ваш выбор</span><h2>Корзина <small>{{ cartCount }}</small></h2></div><button class="modal-close" aria-label="Закрыть корзину" @click="cartOpen = false"><X :size="20" /></button></header>
          <div class="cart-list" v-if="cart.length">
            <article v-for="item in cart" :key="item.key">
              <img :src="item.image"><div class="cart-item-main"><div><h3>{{ item.name }}</h3><p>{{ item.variant }}</p></div><div class="cart-item-bottom"><div class="qty"><button @click="changeQty(item,-1)"><Minus :size="13" /></button><span>{{ item.quantity }}</span><button @click="changeQty(item,1)"><Plus :size="13" /></button></div><b>{{ money(item.price*item.quantity) }}</b></div></div>
              <button class="remove" @click="removeCart(item.key)"><Trash2 :size="16" /></button>
            </article>
          </div>
          <div class="cart-empty" v-else><ShoppingBag :size="34" /><h3>Корзина пока пуста</h3><p>Здесь появятся предметы, которые вы выберете.</p><button class="button dark" @click="cartOpen=false;go('catalog')">Перейти в каталог</button></div>
          <footer v-if="cart.length">
            <div class="free-delivery"><span><Truck :size="17" /> {{ subtotal >= 100000 ? 'Доставка будет бесплатной' : `До бесплатной доставки — ${money(100000-subtotal)}` }}</span><i><b :style="{width:Math.min(100,subtotal/1000)+'%'}"></b></i></div>
            <div class="cart-total"><span>Итого</span><b>{{ money(subtotal) }}</b></div>
            <button class="button dark full" @click="startCheckout">Перейти к оформлению <ArrowRight :size="17" /></button>
            <small>Безопасная тестовая оплата · данные карты не сохраняются</small>
          </footer>
        </aside>
      </div>
    </Transition>

    <Transition name="fade">
      <div v-if="authOpen" class="modal-backdrop auth-backdrop" @click.self="authOpen = false">
        <article class="auth-modal">
          <button class="modal-close" aria-label="Закрыть форму входа" @click="authOpen = false"><X :size="20" /></button>
          <button class="logo">LŪMA<span>interior</span></button>
          <span class="eyebrow">{{ authMode === 'login' ? 'С возвращением' : 'Новый аккаунт' }}</span>
          <h2>{{ authMode === 'login' ? 'Войти в кабинет' : 'Создать аккаунт' }}</h2>
          <p>{{ authMode === 'login' ? 'История заказов, адреса и избранное — в одном месте.' : 'Покупать станет немного удобнее.' }}</p>
          <form @submit.prevent="authenticate">
            <label v-if="authMode==='register'">Имя<input v-model="authForm.name" required placeholder="Анна"></label>
            <label>Email<input v-model="authForm.email" required type="email"></label>
            <label>Пароль<input v-model="authForm.password" required type="password"></label>
            <div class="form-error" v-if="authError">{{ authError }}</div>
            <button class="button dark full">{{ authMode === 'login' ? 'Войти' : 'Зарегистрироваться' }}</button>
          </form>
          <button class="auth-switch" @click="authMode=authMode==='login'?'register':'login';authError=''">{{ authMode === 'login' ? 'Нет аккаунта? Создать' : 'Уже есть аккаунт? Войти' }}</button>
          <small v-if="authMode==='login'">Демо: anna@example.com · demo123</small>
        </article>
      </div>
    </Transition>

    <Transition name="fade">
      <div v-if="checkoutOpen" class="checkout-overlay">
        <header><button class="logo">LŪMA<span>checkout</span></button><button class="modal-close" aria-label="Закрыть оформление заказа" @click="checkoutOpen=false"><X :size="20" /></button></header>
        <div class="checkout-wrap">
          <div class="checkout-progress"><span :class="{active:checkoutStep>=1}"><b>1</b> Контакты</span><i></i><span :class="{active:checkoutStep>=2}"><b>2</b> Оплата</span><i></i><span :class="{active:checkoutStep>=3}"><b>3</b> Готово</span></div>
          <section v-if="checkoutStep < 3" class="checkout-layout">
            <div class="checkout-form">
              <template v-if="checkoutStep===1">
                <span class="eyebrow">Шаг 1 из 2</span><h1>Куда доставить заказ?</h1>
                <div class="form-grid"><label>Имя и фамилия<input v-model="checkoutForm.customer_name"></label><label>Телефон<input v-model="checkoutForm.phone"></label><label class="full-span">Email<input v-model="checkoutForm.email" type="email"></label><label class="full-span">Адрес доставки<textarea v-model="checkoutForm.address"></textarea></label></div>
                <div class="delivery-choice"><label :class="{active:checkoutForm.delivery==='Курьером'}"><input type="radio" v-model="checkoutForm.delivery" value="Курьером"><Truck :size="22" /><span><b>Курьером до двери</b><small>3–5 рабочих дней</small></span><strong>{{ deliveryCost ? money(deliveryCost) : 'Бесплатно' }}</strong></label><label :class="{active:checkoutForm.delivery==='Самовывоз'}"><input type="radio" v-model="checkoutForm.delivery" value="Самовывоз"><Store :size="22" /><span><b>Самовывоз из шоурума</b><small>Москва, Хлебозавод</small></span><strong>Бесплатно</strong></label></div>
                <button class="button dark full" @click="checkoutStep=2">Продолжить <ArrowRight :size="17" /></button>
              </template>
              <template v-else>
                <button class="back-link" @click="checkoutStep=1"><ArrowLeft :size="16" /> Назад</button><span class="eyebrow">Шаг 2 из 2</span><h1>Безопасная оплата</h1>
                <div class="test-mode"><Sparkles :size="19" /><div><b>Тестовый режим</b><span>Деньги не списываются. Используйте любые данные карты.</span></div></div>
                <label class="card-field">Номер карты<div><input value="4242 4242 4242 4242"><CreditCard :size="20" /></div></label>
                <div class="form-grid"><label>Срок действия<input value="12 / 30"></label><label>CVC<input value="123"></label><label class="full-span">Имя на карте<input value="ANNA MOROZOVA"></label></div>
                <label class="save-card"><input type="checkbox" checked> Сохранить карту для следующих покупок</label>
                <button class="button dark full" @click="submitOrder">Оплатить {{ money(total) }} <CreditCard :size="17" /></button>
              </template>
            </div>
            <aside class="order-summary">
              <h3>Ваш заказ <span>{{ cartCount }} товара</span></h3>
              <div class="summary-items"><div v-for="item in cart"><img :src="item.image"><span><b>{{ item.name }}</b><small>{{ item.variant }} · {{ item.quantity }} шт.</small></span><strong>{{ money(item.price*item.quantity) }}</strong></div></div>
              <div class="promo-field"><input v-model="promoInput" placeholder="Промокод"><button @click="applyPromo">Применить</button></div><p class="promo-message" :class="{error:promoError}">{{ promoError || (promo ? `Скидка ${promo.discount}% применена` : '') }}</p>
              <div class="summary-totals"><span>Товары <b>{{ money(subtotal) }}</b></span><span v-if="promo">Скидка <b class="discount">− {{ money(discount) }}</b></span><span>Доставка <b>{{ deliveryCost ? money(deliveryCost) : 'Бесплатно' }}</b></span><strong>Итого <b>{{ money(total) }}</b></strong></div>
            </aside>
          </section>
          <section v-else class="order-success"><span><Check :size="38" /></span><div class="eyebrow">Заказ оплачен</div><h1>Спасибо за ваш выбор</h1><p>Заказ <b>{{ orderResult.id }}</b> уже передан команде LŪMA.<br>Подтверждение отправлено на {{ checkoutForm.email }}.</p><div><span>Сумма заказа <b>{{ money(orderResult.total) }}</b></span><span>Статус оплаты <b>Успешно · тест</b></span><span>Telegram <b>{{ orderResult.telegram.sent ? 'Отправлено' : 'Demo-режим' }}</b></span></div><button class="button dark" @click="checkoutOpen=false;go(user?'account':'home')">{{ user ? 'Посмотреть заказ' : 'Вернуться на главную' }} <ArrowRight :size="17" /></button></section>
        </div>
      </div>
    </Transition>

    <Transition name="fade"><div class="toast" v-if="toast"><Check :size="17" />{{ toast }}</div></Transition>

    <Transition name="fade">
      <div v-if="productEditor" class="modal-backdrop" @click.self="productEditor=null">
        <article class="editor-modal">
          <header><div><span class="eyebrow">Каталог</span><h2>{{ productDraft.id ? 'Редактировать товар' : 'Новый товар' }}</h2></div><button class="modal-close" aria-label="Закрыть редактор" @click="productEditor=null"><X :size="20" /></button></header>
          <div class="editor-form">
            <label class="full-span">Название<input v-model="productDraft.name"></label>
            <label>Категория<select v-model.number="productDraft.category_id"><option v-for="item in categories" :value="item.id">{{ item.name }}</option></select></label>
            <label>Артикул<input v-model="productDraft.sku"></label>
            <label>Цена, ₽<input v-model.number="productDraft.price" type="number"></label>
            <label>Старая цена<input v-model.number="productDraft.old_price" type="number"></label>
            <label>Остаток<input v-model.number="productDraft.stock" type="number"></label>
            <label>Бейдж<input v-model="productDraft.badge"></label>
            <label>Материал<input v-model="productDraft.material"></label>
            <label>Цвет<input v-model="productDraft.color"></label>
            <label>Комната<input v-model="productDraft.room"></label>
            <label class="full-span">Фото (URL)<input v-model="productDraft.image"></label>
            <label class="full-span">Описание<textarea v-model="productDraft.description"></textarea></label>
          </div>
          <footer><button class="outline-button" @click="productEditor=null">Отмена</button><button class="button dark small" @click="saveProduct">Сохранить товар</button></footer>
        </article>
      </div>
    </Transition>
  </div>
</template>
