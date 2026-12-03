<script setup>
import { computed, ref, onMounted } from 'vue'
import { Search, CalendarDays, MapPin, Users } from 'lucide-vue-next'
import { eventService } from '../../api/events'
import { participationService } from '../../api/participations'
import { lookupService } from '../../api/lookups'
import { meService } from '../../api/me'
import { useRoute } from 'vue-router'

// ─── Filters ───
const search = ref('')
const region = ref('All Locations')
const dateRange = ref('All Upcoming')
const program = ref('All Programs')

// Mindanao cities (matches AdminEvents.vue create form)
const cities = [
  'Bayugan City', 'Bislig City', 'Cagayan de Oro City', 'Cotabato City',
  'Dapitan City', 'Davao City', 'Digos City', 'Dipolog City', 'Gingoog City',
  'Iligan City', 'Isabela City', 'Kidapawan City', 'Koronadal City',
  'Lamitan City', 'Mati City', 'Malaybalay City', 'Marawi City',
  'Oroquieta City', 'Ozamiz City', 'Pagadian City', 'Panabo City',
  'Samal City', 'Surigao City', 'Tacurong City', 'Tagum City',
  'Tangub City', 'Tandag City', 'Valencia City', 'Zamboanga City'
]
const regions = ['All Locations', ...cities]
const programs = ref([])
const userProgramCodes = ref([])

const route = useRoute()

// ─── State ───
const events = ref([])
const participations = ref([])   // [{ id, event, status, ... }]
const loading = ref(true)
const loadError = ref(null)
const actionError = ref(null)
const busyEventId = ref(null)    // for button loading state

// Map eventId → participationId (only for ACTIVE joins)
const activeJoinMap = computed(() => {
  const map = new Map()
  for (const p of participations.value) {
    if (p.status === 'registered' || p.status === 'attended') {
      map.set(p.event, p.id)
    }
  }
  return map
})

// ─── Fetch ───
async function loadAll() {
  loading.value = true
  loadError.value = null
  try {
    const [evRes, partRes, progRes, meRes] = await Promise.all([
      eventService.list(),
      participationService.myParticipations(),
      lookupService.programs(),
      meService.get(),
    ])
    events.value = evRes.data
    participations.value = partRes.data
    programs.value = progRes.data
    // Extract user's program codes from me endpoint
    userProgramCodes.value = meRes.data?.volunteer?.programs || []
  } catch (err) {
    loadError.value = err.response?.data?.detail || 'Failed to load events.'
    console.error(err)
  } finally {
    loading.value = false
  }
}

async function loadPrograms() {
  try {
    const { data } = await lookupService.programs()
    programs.value = data
  } catch (err) {
    console.error('Failed to load programs:', err)
  }
}

onMounted(async () => {
  // Read program filter from query params
  if (route.query.program) {
    program.value = parseInt(route.query.program, 10)
  }
  await loadAll()
})

// ─── Helpers ───
const programLabel = (id) => {
  const p = programs.value.find(x => x.id === id)
  return p ? p.name : id
}

const slotsLeft = (event) => {
  const quota = event.quota || 0
  const taken = event.registered_count || 0
  return Math.max(quota - taken, 0)
}

const isJoinable = (event) => {
  if (!event.end_datetime) return false
  const now = new Date()
  const end = new Date(event.end_datetime)
  if (end <= now) return false
  const hoursLeft = (end - now) / (1000 * 60 * 60)
  return hoursLeft >= 24
}

const getEventStatus = (event) => {
  const slotsLeftVal = slotsLeft(event)
  const live = event.live_status || 'Scheduled'
  if (live === 'Concluded') {
    return { label: 'Concluded', class: 'closed' }
  }
  if (slotsLeftVal <= 0 || !isJoinable(event)) {
    return { label: 'Closed', class: 'closed' }
  }
  if (live === 'Happening Soon' || live === 'Happening Now') {
    return { label: live, class: 'recruiting' }
  }
  return { label: 'Recruiting', class: 'recruiting' }
}

const isJoined = (eventId) => activeJoinMap.value.has(eventId)

const formatDate = (iso) => {
  if (!iso) return 'Date to be announced'
  const d = new Date(iso)
  return d.toLocaleDateString('en-US', {
    month: 'short', day: 'numeric', year: 'numeric'
  })
}

// ─── Filtered list (works on raw API fields) ───
const filteredEvents = computed(() => {
  const s = search.value.trim().toLowerCase()
  return events.value.filter(event => {
    const matchesSearch = !s || [
      event.name, event.location, event.description
    ].some(f => (f || '').toLowerCase().includes(s))

    const matchesProgram =
      program.value === 'All Programs'
        ? true
        : program.value === 'My Programs'
          ? userProgramCodes.value.includes(event.program?.code)
          : event.program?.id === program.value

    const matchesRegion =
      region.value === 'All Locations' ||
      (event.location || '').toLowerCase().includes(region.value.toLowerCase()) ||
      (event.city || '').toLowerCase().includes(region.value.toLowerCase())

    // Exclude concluded events from the volunteer portal
    const matchesNotConcluded = (event.live_status || 'Scheduled') !== 'Concluded'

    // Date filter - based on event start_datetime
    let matchesDate = true
    const now = new Date()
    const start = new Date(event.start_datetime)
    const diffDays = (start - now) / (1000 * 60 * 60 * 24)
    
    if (dateRange.value === 'All Upcoming') {
      matchesDate = start >= now
    } else if (dateRange.value === 'This Month') {
      matchesDate = start >= now &&
        start.getMonth() === now.getMonth() &&
        start.getFullYear() === now.getFullYear()
    } else if (dateRange.value === 'Soon (7 days)') {
      matchesDate = start >= now && diffDays <= 7
    } else if (dateRange.value === 'Today') {
      matchesDate = start.toDateString() === now.toDateString()
    }

    return matchesSearch && matchesProgram && matchesRegion && matchesNotConcluded && matchesDate
  })
})

// ─── Actions ───
async function joinEvent(eventId) {
  actionError.value = null
  busyEventId.value = eventId
  try {
    const { data } = await eventService.join(eventId)
    // Add or replace the participation row
    const idx = participations.value.findIndex(p => p.event === eventId)
    if (idx !== -1) participations.value[idx] = data
    else participations.value.push(data)

    // Optimistically bump registered_count
    const ev = events.value.find(e => e.id === eventId)
    if (ev) ev.registered_count = (ev.registered_count || 0) + 1
  } catch (err) {
    actionError.value = err.response?.data?.detail || 'Could not join event.'
    console.error(err)
  } finally {
    busyEventId.value = null
  }
}

async function cancelSignup(eventId) {
  const participationId = activeJoinMap.value.get(eventId)
  if (!participationId) return

  actionError.value = null
  busyEventId.value = eventId
  try {
    const { data } = await participationService.cancel(participationId)
    const idx = participations.value.findIndex(p => p.id === participationId)
    if (idx !== -1) participations.value[idx] = data

    // Optimistically decrement registered_count
    const ev = events.value.find(e => e.id === eventId)
    if (ev && ev.registered_count > 0) ev.registered_count -= 1
  } catch (err) {
    actionError.value = err.response?.data?.detail || 'Could not cancel signup.'
    console.error(err)
  } finally {
    busyEventId.value = null
  }
}
</script>

<template>
  <section class="user-hero user-hero-events">
    <div>
      <h1>Make a difference.<br />Volunteer with Pahinungód.</h1>
      <p>MAKIBAHAGI, MAGLINGKOD, MAG PAHINUNGÓD</p>
    </div>
  </section>

  <section class="user-content user-events-content">
    <div class="user-event-filters">
      <label class="user-search">
        <Search :size="16" />
        <input v-model="search" placeholder="Search missions, locations, or coordinators..." />
      </label>

      <select v-model="region" aria-label="Filter by location">
        <option v-for="r in regions" :key="r" :value="r">{{ r }}</option>
      </select>

      <select v-model="dateRange" aria-label="Filter by date">
        <option>All Upcoming</option>
        <option>This Month</option>
        <option>Soon (7 days)</option>
        <option>Today</option>
      </select>

      <select v-model="program" aria-label="Filter by program" class="user-program-filter">
        <option value="All Programs">All Programs</option>
        <option value="My Programs">Events in Programs I'm In</option>
        <option v-for="p in programs" :key="p.id" :value="p.id">{{ p.name }}</option>
      </select>
    </div>

    <div class="user-results-line">
      <span>{{ filteredEvents.length }} volunteer opportunities</span>
      <span>Find an activity that works for you.</span>
    </div>

    <div v-if="loading" class="user-empty-state">
      <p>Loading events…</p>
    </div>

    <div v-else-if="loadError" class="user-empty-state">
      <h2>Could not load events</h2>
      <p>{{ loadError }}</p>
      <button class="user-button user-button-outline" @click="loadAll">Retry</button>
    </div>

    <div v-else-if="filteredEvents.length" class="user-event-grid">
      <article
        v-for="event in filteredEvents"
        :key="event.id"
        class="user-event-card"
      >
        <img
          class="user-event-image"
          :src="event.cover_image || '/images/programs/bloodletting.jpg'"
          :alt="event.name"
        />

        <div class="user-event-body">
          <span class="user-eyebrow">{{ event.program?.name || 'Program' }}</span>

          <div class="user-event-meta">
            <CalendarDays :size="12" />
            {{ formatDate(event.start_datetime) }} · {{ event.location || 'Location to be announced' }}
          </div>

          <h2>{{ event.name }}</h2>
          <p class="user-event-description">{{ event.description }}</p>

          <div class="user-event-footer">
            <div class="user-event-prerequisites">
              <span v-for="tag in (event.prerequisites || [])" :key="tag">
                {{ tag }}
              </span>
            </div>

            <div class="user-event-lead">
              <span v-if="isJoined(event.id)">✅ You are registered</span>
              <strong v-else>
                <Users :size="13" />
                {{ slotsLeft(event) }} slots left
              </strong>
            </div>

            <button
              v-if="!isJoined(event.id)"
              class="user-button user-button-primary"
              type="button"
              :disabled="busyEventId === event.id || slotsLeft(event) <= 0 || !isJoinable(event)"
              @click="joinEvent(event.id)"
            >
              {{ busyEventId === event.id ? 'Joining…' : (slotsLeft(event) <= 0 ? 'Fully Booked' : !isJoinable(event) ? 'Sign-ups Closed' : 'Be a Volunteer') }}
            </button>

            <button
              v-else
              class="user-button user-button-outline"
              type="button"
              :disabled="busyEventId === event.id"
              @click="cancelSignup(event.id)"
            >
              {{ busyEventId === event.id ? 'Cancelling…' : 'Cancel Signup' }}
            </button>
          </div>
        </div>
      </article>
    </div>

    <div v-else class="user-empty-state">
      <Search :size="30" />
      <h2>No events found</h2>
      <p>Try changing your search or filters.</p>
      <button
        class="user-button user-button-outline"
        type="button"
        @click="search = ''; region = 'All Locations'; program = 'All Programs'; dateRange = 'All Upcoming'"
      >
        Clear filters
      </button>
    </div>

    <p v-if="actionError" style="color:#d32f2f; font-size:0.9rem; text-align:center; padding: 12px;">
      {{ actionError }}
    </p>

  </section>
</template>
