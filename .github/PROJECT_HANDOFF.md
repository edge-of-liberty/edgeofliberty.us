# The Edge of Liberty — system handoff

Updated December 26, 2026. This is a conversational architecture handoff, not a verified audit of every deployed component.

## Sites and repository

- Public website: https://www.edgeofliberty.us
- Repository: `edge-of-liberty/edgeofliberty.us`, default branch `main`.
- The repository contains website sources and shared build tooling for The Edge of Liberty and Create Happiness House. See the root README for current local paths and build instructions; its documented path may differ from older conversation notes.
- The website is generated locally and published via GitHub Pages. The normal publishing command in the README is `./_src/process_orders.sh && ./_src/build.sh all`; the build also handles the standalone CHH site.
- Existing public content includes event/date pages, vendor pages, historical 2026 vendor recognition, current 2027 listings, and CHH content.

## Vendor pages and source data

- Each vendor has an existing public website page with a normalized slug and public URL. Page generation and updates belong to the local publisher.
- 2026 vendor/planning data is historical; 2027 vendor/planning data supports current bookings and attendance.
- Google Sheets supports planning, orders, and submission history. Returning-vendor identification, duplicate prevention, and page-only updates were implemented/tested.
- A Facebook-sharing feature should use **already published public vendor URLs**, not create another vendor directory or change page generation.

## Booking and payments

- Production booking: `/book/`, PayPal Live.
- End-to-end testing: `/booktest/`, PayPal Sandbox; retained for future testing.
- Booking backend: AWS Lambda, email verification, vendor registration, PayPal payment capture, Google Sheets/order history, and notifications.
- 2027 schedule: 13 fairs; initial prices were $250 season pass and $25 per individual date. Variable pricing is a separate future project.
- Transactional communications: verification code; vendor payment receipt; organizer paid-order notice; vendor page-live/update notice.
- Booking release reported December 21, 2026: website commit `e77b508`, backend commit `3ba0f0a`, Lambda revision `rev-vunzd`, release tag `booking-v1.0.0`. Treat these as historical identifiers, not current HEAD.

## Order processing caveat

On December 26, 2026, the first real production order exposed a legacy Gmail/PayPal importer still invoked by the local processing command, raising `RuntimeError: PayPal payment recipient not recognized`. Codex was tasked with repairing this. Resolution is **not verified in this handoff**. The traceback proves local processing failed, not that payment capture failed. Do not replay Gmail notifications, duplicate a payment, or change checkout as part of unrelated Facebook work.

## Deployment and safeguards

- GitHub Pages publishes the website; AWS CLI was adopted for Lambda deployment in place of the old GitHub Actions backend deployment.
- Keep Live and Sandbox PayPal separated; preserve duplicate prevention and notification behavior.
- Do not alter `/book/`, `/booktest/`, Lambda, PayPal, order sheets, calendar/date logic, local publisher, transactional emails, or deployment credentials to implement social sharing.
- The root README contains more detailed operational rules and is authoritative for current repository workflows.

## Facebook project boundary

- The Edge of Liberty has a Facebook Page and a public community group.
- The proposed Facebook API work concerns distribution of existing public vendor-page links, motivated by Meta One external-link limits/charges. No Graph API integration has been established as implemented here.
- Whether official Page or Group API posting avoids those restrictions is **unverified**; investigate platform rules separately.
- Facebook integration should be isolated from booking, payments, calendars, and page generation. No new vendor database is needed.

## Other separate roadmap items

Variable pricing, Batshit Crazy Farms store migration, CHH tour booking, and optional consolidated vendor purchase statements are separate projects.

## Publication note

This file lives in `.github/` to keep internal documentation out of normal GitHub Pages/Jekyll publication. It is repository-visible, not confidential: do not store secrets here. If the deployment process later copies all repository files verbatim, re-check its exclusion rules.
