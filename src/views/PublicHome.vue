<script setup>

import { ref, onMounted } from 'vue';

import {
  Menu,
  ArrowUpRight,
  CalendarDays,
  Mail,
  Facebook,
  Instagram,
  Linkedin
} from 'lucide-vue-next';
import { eventService } from '../api/events';
import api from '../api/client';

const menuopen = ref(false);

const programs = ref([]);
const programsLoading = ref(true);
const programsError = ref(null);

const events = ref([]);
const eventsLoading = ref(true);
const eventsError = ref(null);

// ─── Marketing metadata per backend Program.code ───
const PROGRAM_DETAILS = {
  AFFIRMATIVE_ACTION_PROGRAM: {
    category: 'Education and Tutoring',
    image: '/images/programs/aap.jpg',
    description: 'Providing intensive tutorial sessions, college admission test prep, and customized learning materials.',
  },
  DISASTER_RISK_REDUCTION: {
    category: 'Community Development',
    image: '/images/programs/donation.jpg',
    description: 'Training communities for disaster preparedness and emergency response.',
  },
  TUTORIAL_SERVICE_PROGRAM: {
    category: 'Education and Tutoring',
    image: '/images/programs/education.jpg',
    description: 'Helping communities access learning support and educational activities.',
  },
  UP_BARMM_MBHTE_MOU: {
    category: 'Community Development',
    image: '/images/programs/bloodletting.jpg',
    description: 'Peace education and community assistance in the Bangsamoro region.',
  },
  TEACHER_DEVELOPMENT_PROGRAM: {
    category: 'Education and Tutoring',
    image: '/images/programs/gurongpahinungod.jpg',
    description: 'Deploying graduate volunteers and student teachers to rural schools in Davao Region and BARMM.',
  },
  UGNAYAN_NG_PAHINUNGOD_ONLINE: {
    category: 'Community Development',
    image: '/images/programs/education.jpg',
    description: 'Remote volunteer opportunities for online learning and outreach.',
  },
  ENVIRONMENTAL_AWARENESS_PROGRAM: {
    category: 'Environment',
    image: '/images/programs/nature.jpg',
    description: 'Supporting environmental awareness, conservation, and community-led activities.',
  },
}

const FALLBACK = {
  category: 'Community Development',
  image: '/images/programs/bloodletting.jpg',
  description: 'A volunteer initiative by Ugnayan ng Pahinungód.',
}

async function loadPrograms() {
  programsLoading.value = true;
  programsError.value = null;
  try {
    const { data } = await api.get('/programs/');
    programs.value = data.map(p => {
      const meta = PROGRAM_DETAILS[p.code] || FALLBACK;
      return {
        id: p.id,
        code: p.code,
        title: p.name,
        category: meta.category,
        image: meta.image,
        description: meta.description,
      };
    });
  } catch (err) {
    programsError.value = err.response?.data?.detail || 'Failed to load programs.';
    console.error(err);
  } finally {
    programsLoading.value = false;
  }
}

async function loadEvents() {
  eventsLoading.value = true;
  eventsError.value = null;
  try {
    const { data } = await eventService.list();
    const now = new Date();
    const upcoming = data
      .filter(e => e.live_status !== 'Concluded' && new Date(e.end_datetime) > now)
      .sort((a, b) => new Date(a.start_datetime) - new Date(b.start_datetime))
      .slice(0, 6);
    events.value = upcoming;
  } catch (err) {
    eventsError.value = err.response?.data?.detail || 'Failed to load events.';
    console.error(err);
  } finally {
    eventsLoading.value = false;
  }
}

onMounted(() => {
  loadPrograms();
  loadEvents();
});

const formatDate = (iso) => {
  if (!iso) return 'Date to be announced';
  const d = new Date(iso);
  return d.toLocaleDateString('en-US', {
    month: 'short', day: 'numeric', year: 'numeric'
  });
};

const slotsLeft = (event) => {
  const quota = event.quota || 0;
  const taken = event.registered_count || 0;
  return Math.max(quota - taken, 0);
};

const locations = [
  [
    'Davao Region',
    'Community literacy and volunteer service stations across the region.',
    '14 Projects'
  ],
  [
    'South Cotabato',
    'Agricultural support and indigenous community education hubs.',
    '8 Projects'
  ],
  [
    'BARMM',
    'Peace education and high school admission tutoring programs.',
    '6 Projects'
  ],
  [
    'Bukidnon',
    'Upland watershed protection and rural clinic assistance.',
    '5 Projects'
  ],
  [
    'Cotabato',
    'Peace education and community-based education programs.',
    '5 Projects'
  ]
];

</script>

<template>

  <div class="site user-site">

    <!-- navbar -->

    <header class="navbar">

      <a class="brand" href="#home">

        <img
          src="/images/logos/pahinungod-logo.png"
          alt="Ugnayan ng Pahinungod"
          class="brand-logo"
        />

        <div>

          <div class="brand-univ">
            UNIVERSITY OF THE PHILIPPINES - MINDANAO
          </div>

          <div class="brand-name">
            UGNAYAN NG PAHINUNGOD
          </div>

        </div>

      </a>

      <button
        class="menu-toggle"
        @click="menuopen = !menuopen"
        aria-label="Toggle menu"
      >
        <Menu :size="20" />
      </button>

      <nav :class="{ open: menuopen }">

        <a class="active" href="#home">Home</a>
        <a href="#about">About</a>
        <a href="#programs">Programs</a>
        <a href="#events">Upcoming Events</a>
        <a href="#register">Register</a>
        <router-link to="/login">Log in</router-link>

      </nav>

    </header>

    <main>

      <!-- hero -->

      <section id="home" class="hero">

        <div class="hero-overlay"></div>

        <div class="hero-content">

          <h1>
            Make a difference.<br />
            Volunteer with Pahinungód.
          </h1>

          <p>
            MAKIBAHAGI, MAPLINGKOD, MAG PAHINUNGÓD
          </p>

        </div>

      </section>

      <!-- about -->

      <section id="about" class="about section">

        <div class="about-gallery">

          <div class="gallery-tile tile-1">

            <img
              src="/images/gallery/gallery1.jpg"
              alt="Ugnayan ng Pahinungod activity"
            />

          </div>

          <div class="gallery-tile tile-2">

            <img
              src="/images/gallery/gallery2.jpg"
              alt="Ugnayan ng Pahinungod activity"
            />

          </div>

          <div class="gallery-tile tile-3">

            <img
              src="/images/gallery/gallery3.jpg"
              alt="Ugnayan ng Pahinungod activity"
            />

          </div>

          <div class="gallery-tile tile-4">

            <img
              src="/images/gallery/gallery4.jpg"
              alt="Ugnayan ng Pahinungod activity"
            />

          </div>

          <div class="gallery-tile tile-5">

            <img
              src="/images/gallery/gallery5.jpg"
              alt="Ugnayan ng Pahinungod activity"
            />

          </div>

          <div class="gallery-tile tile-6">

            <img
              src="/images/gallery/gallery6.jpg"
              alt="Ugnayan ng Pahinungod activity"
            />

          </div>

          <div class="gallery-tile tile-7">

            <img
              src="/images/gallery/gallery7.jpg"
              alt="Ugnayan ng Pahinungod activity"
            />

          </div>

          <div class="gallery-tile tile-8">

            <img
              src="/images/gallery/gallery8.jpg"
              alt="Ugnayan ng Pahinungod activity"
            />

          </div>

          <div class="gallery-tile tile-9">

            <img
              src="/images/gallery/gallery9.jpg"
              alt="Ugnayan ng Pahinungod activity"
            />

          </div>

        </div>

        <div class="about-copy">

          <div class="eyebrow">
            UP MINDANAO · VOLUNTEER SERVICE
          </div>

          <h2>About Us.</h2>

          <div class="about-block">

            <h3>Vision</h3>

            <p>
              UP in the service of the underserved communities through
              volunteerism.
            </p>

          </div>

          <div class="about-block">

            <h3>Mission</h3>

            <p>
              To lead in innovative and transformative engagements as the
              public service university committed to the empowerment of
              the people and selfless service to the nation.
            </p>

          </div>

          <div class="about-block">

            <h3>Guiding Principles</h3>

            <ul>

              <li>The University is in the service of the nation</li>

              <li>Prioritization of the underserved communities</li>

              <li>The volunteer as the embodiment of public service</li>

              <li>
                Mutuality of interests: University, volunteers & communities
              </li>

            </ul>

          </div>

        </div>

      </section>

      <!-- programs -->

      <section id="programs" class="section programs-section">

        <div class="section-heading">

          <h2>Featured Programs.</h2>

        </div>

        <div v-if="programsLoading" class="user-program-grid">
          <p>Loading programs…</p>
        </div>
        <div v-else-if="programsError" class="user-program-grid">
          <p>Failed to load programs: {{ programsError }}</p>
        </div>
        <div v-else class="user-program-grid">
          <article
            v-for="program in programs"
            :key="program.id"
            class="user-program-card user-program-page-card"
          >
            <img :src="program.image" :alt="program.title" />

            <div class="user-program-card-body">
              <span class="user-eyebrow">{{ program.category }}</span>
              <h2>{{ program.title }}</h2>
              <p>{{ program.description }}</p>

              <RouterLink to="/register" class="user-button user-button-primary">
                Learn more
                <ArrowUpRight :size="15" />
              </RouterLink>
            </div>
          </article>
        </div>

      </section>

      <!-- events -->

      <section id="events" class="section events-section">

        <div class="section-heading">

          <h2>Upcoming Events.</h2>

        </div>

        <div class="user-event-grid" v-if="!eventsLoading && !eventsError">
          <article
            v-for="event in events"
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
                {{ formatDate(event.start_datetime) }} · {{ event.location }}
              </div>

              <h2>{{ event.name }}</h2>
              <p class="user-event-description">{{ event.description }}</p>

              <router-link to="/register" class="user-button user-button-primary">
                See Event
                <ArrowUpRight :size="15" />
              </router-link>
            </div>
          </article>
        </div>
        <div v-else-if="eventsLoading" class="user-event-grid">
          <p>Loading events…</p>
        </div>
        <div v-else class="user-event-grid">
          <p>Failed to load events: {{ eventsError }}</p>
        </div>

      </section>

      <!-- map -->

      <section class="section map-section">

        <div class="map-card">

          <div class="mindanao-map">

            <img
              src="/images/map/mindanao-map.png"
              alt="Map of Mindanao"
              class="mindanao-map-image"
            />

            <div class="map-marker marker-barmm">

              <span></span>

              BARMM

            </div>

            <div class="map-marker marker-south-cotabato">

              <span></span>

              SOUTH COTABATO

            </div>

            <div class="map-marker marker-davao">

              <span></span>

              DAVAO

            </div>

            <div class="map-marker marker-bukidnon">

              <span></span>

              BUKIDNON

            </div>

            <div class="map-marker marker-cotabato">

              <span></span>

              COTABATO

            </div>

          </div>

          <div class="locations">

            <div class="eyebrow">
              ACTIVITY LOCATIONS
            </div>

            <h3>
              Active Operational Clusters
            </h3>

            <div
              v-for="location in locations"
              :key="location[0]"
              class="location-row"
            >

              <div>

                <strong>

                  <span class="dot"></span>

                  {{ location[0] }}

                </strong>

                <p>
                  {{ location[1] }}
                </p>

              </div>

              <small>
                {{ location[2] }}
              </small>

            </div>

            <a href="#" class="directory-link">

              Explore Full Regional Directory

              <ArrowUpRight :size="13" />

            </a>

          </div>

        </div>

      </section>

      <!-- cta -->

      <section id="register" class="cta-section">

        <div class="cta">

          <span class="pill">
            READY TO MAKE A DIFFERENCE?
          </span>

          <h2>
            Serve with Pahinungód.<br />
            Be the change Mindanao needs.
          </h2>

          <p>
            Whether you are a student exploring your first community
            immersion, an alumnus giving back, or a community partner
            seeking collaborative impact, there is a place for your
            compassion and skills.
          </p>

          <div class="cta-buttons">

            <router-link class="primary-btn" to="/register">

              Register as Volunteer

              <ArrowUpRight :size="14" />

            </router-link>

            <a class="secondary-btn" href="#">
              Partner with Us
            </a>

          </div>

          <div class="cta-features">

            <span>✓ Free comprehensive orientation</span>

            <span>✓ UP-accredited service hours</span>

            <span>✓ Official certificate of community service</span>

          </div>

        </div>

      </section>

    </main>

    <!-- footer -->

    <footer>

      <div class="footer-main">

        <div class="footer-brand">

          <div class="footer-logos">

            <img
              src="/images/logos/uplogo.png"
              alt="UP Mindanao"
            />

            <img
              src="/images/logos/pahinungod-logo.png"
              alt="Ugnayan ng Pahinungód"
            />

            <img
              src="/images/logos/upminlogo.png"
              alt="UP Mindanao"
            />

          </div>

        </div>

        <div>

          <div class="footer-title">
            QUICK LINKS
          </div>

          <a href="#">Public Portal</a>

          <a href="#about">About Us</a>

          <a href="#programs">Featured Programs</a>

          <a href="#events">Upcoming Events</a>

        </div>

        <div>

          <div class="footer-title">
            PORTALS & ACCESS
          </div>

          <a href="#">Student Volunteer Login</a>

          <a href="#">Faculty Coordinator Portal</a>

          <a href="#">Partner Organization</a>

          <a href="#">Admin Console</a>

          <a href="#">New Volunteer Onboarding</a>

        </div>

        <div>

          <div class="footer-title">
            ENGAGEMENT
          </div>

          <p>
            Join the movement. Receive volunteer dispatches and
            emergency mobilization calls.
          </p>

          <div class="email-row">

            <input
              type="email"
              placeholder="Your email address"
            />

            <button>
              Join
            </button>

          </div>

          <div class="socials">

            <Mail :size="14" />

            <Facebook :size="14" />

            <Instagram :size="14" />

            <Linkedin :size="14" />

          </div>

        </div>

      </div>

      <div class="footer-bottom">

        <span>

          © 2026 Ugnayan ng Pahinungód · UP Mindanao.
          University of the Philippines System.
          All rights reserved.

        </span>

        <span>

          Privacy Policy &nbsp;&nbsp;
          Terms of Service &nbsp;&nbsp;
          UP System Mandate

        </span>

      </div>

    </footer>

  </div>

</template>