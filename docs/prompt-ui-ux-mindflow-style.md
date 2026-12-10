# Prompt UI/UX — Intelligent Phishing & Scam Detection System
## Gaya referensi: Mindflow (gambar terlampir)

Gunakan prompt di bawah ini di Figma Make / Google Stitch / v0 / Bolt / AI UI generator lainnya.
Copy-paste seluruh blok PROMPT UTAMA.

---

## PROMPT UTAMA (English — copy-paste)

```
Design a modern mobile app UI/UX in the exact visual style of the reference image (Mindflow app), but adapt all content to an "Intelligent Phishing & Scam Detection System" — an Android security app that uses Machine Learning to detect phishing URLs and scam messages in Bahasa Indonesia.

VISUAL STYLE — follow the reference strictly:
- 3 phone screens side-by-side, light theme, soft pastel background (pale mint-blue gradient, #E8F6F3 to #F8FAFC)
- White cards with very rounded corners (24-32px radius), soft drop shadows, clean minimal layout, lots of white space
- Sans-serif font, bold black headings, small grey subtext (#6B7280)
- Accent colors: teal #0F766E as primary, soft purple #7C3AED only for the active bottom-nav icon, green #16A34A for Safe, orange #EA580C for Warning, red #DC2626 for Dangerous
- Small circular icon badges, pill-shaped filter chips, thin progress bars
- Top status bar 11:30, back arrow and bell icon in the header
- Bottom navigation bar with 5 icons, active icon inside a purple filled circle
- No dark mode, no neon, no gradients on cards — cards stay pure white

SCREEN 1 — Welcome / AI Assistant (adapted from Mindflow welcome):
- Header: back arrow left, bell icon right, centered title "ShieldGuard"
- Headline: "Hey, I'm Shieldy"
- Subheadline: "Your AI-powered digital security partner. Check links and messages before you trust them."
- Center: a cute friendly white robot mascot with a shield badge on its chest (instead of "AI" badge), small antenna, smiling face, soft shadow below it
- Two small cards at the bottom, side-by-side:
  1. Icon link, title "Check a URL", subtitle "Paste a suspicious link"
  2. Icon message, title "Check a Message", subtitle "Paste a scam message"
- Bottom input bar, rounded pill: "+ Paste URL or message to check..." with a send arrow on the right

SCREEN 2 — Dashboard (adapted from Mindflow dashboard):
- Header: small round avatar photo top-left, "Hey, Azzabar" next to it, bell icon top-right
- Big headline: "Good Evening," on one line, "Stay Safe" bold on the next line
- Subheadline: "Let's make today safe"
- Date pill on the right: calendar icon "Tue, 8 Dec"
- 2x2 stats cards grid:
  1. Icon shield, "Threats Blocked", big number "04", small text "Need immediate attention"
  2. Icon star, "Safe Rate", big number "97%", small text "↑ 4% Up from last month" in green
  3. Icon sparkle, "Messages Checked", big number "12", small text "↑ 4% Created this week" in green
  4. Icon chart, "Avg. Risk Score", big number "31%", small text "Across all checks"
- Section header: "Risk Queue" on the left, "See All" on the right
- One list card: icon document, title "Fake BCA Login Page", "Company: BCA | Priority: High | Score: 78%", red "High" badge on the right
- Second list card partially visible below it: "Fake Giveaway Link", "Retail | Medium | 62%"
- Bottom navigation visible

SCREEN 3 — Check History / Task List (adapted from Mindflow Task List):
- Header: back arrow left, bell icon right, centered title "Check History"
- Filter pills row: "All" (selected, white), "12 Safe", "3 Dangerous", "5 Warning" — numbers in colored circles
- Vertical list of check cards, each with:
  - Small icon in a circle on the left (link icon / message icon / pen icon)
  - Bold title, 2-line grey description
  - Due/date row: calendar icon "Checked: Dec 8, 2026" on the left, small avatar on the right
  - Thin progress bar at the bottom of the card showing risk percentage on the right (80%, 60%, 30%, 50%)
- List items:
  1. "Fake BCA Login URL" — "Phishing login page mimicking BCA bank" — 80%
  2. "Verify OTP Scam Message" — "Message asking for OTP code via link" — 60%
  3. "Free Gift Giveaway Link" — "Fake giveaway asking for admin fee" — 30%
  4. "Promo Spam Message" — "Discount promo with suspicious short link" — 50%
- All text in English for the UI chrome, but the scam examples are in Bahasa Indonesia where natural

OVERALL REQUIREMENTS:
- Mobile app UI only, portrait phone mockups, 3 screens in one image
- High fidelity, clean, modern, Dribbble / Behance quality
- Consistent spacing, alignment, and typography across all 3 screens
- No lorem ipsum, all text must be real and relevant to phishing/scam detection
- Bahasa Indonesia for user-facing content inside the cards where appropriate, English for navigation labels
```

---

## PROMPT SINGKAT (untuk image generator seperti Midjourney / DALL-E / Nano Banana)

```
Three modern mobile app UI screens side by side, in the style of Mindflow app — light pastel mint background, white rounded cards with soft shadows, clean minimal sans-serif typography, teal primary color, purple active nav icon. Screen 1: cute white shield robot mascot, "Hey, I'm Shieldy, Your AI-powered digital security partner", two cards "Check a URL" and "Check a Message", bottom input bar. Screen 2: dashboard "Good Evening, Stay Safe", 2x2 stats cards Threats Blocked 04, Safe Rate 97%, Messages Checked 12, Avg Risk 31%, Risk Queue list. Screen 3: Check History list with filter pills All / Safe / Dangerous, task cards with progress bars 80%, 60%, 30%, 50%. High fidelity mobile UI, portrait phones, Dribbble quality --ar 16:9
```

---

## PETA ADAPTASI — Mindflow → Phishing App

| Di referensi (Mindflow) | Diubah jadi (Phishing App) |
|---|---|
| Mindflow, AI productivity partner | ShieldGuard / Shieldy, AI security partner |
| Robot AI mascot | Robot perisai, badge shield di dada |
| Analyse all my project | Check a URL |
| 7 days comeback plan | Check a Message |
| Ask anything about your project... | Paste URL or message to check... |
| Hey, James Anderson / Good Evening, Sean | Hey, Azzabar / Good Evening, Stay Safe |
| Deaf Project 04, Revival Rate 68% | Threats Blocked 04, Safe Rate 97% |
| AI Plans Created 12, Avg. Revival 69% | Messages Checked 12, Avg. Risk 31% |
| Revival Queue, Invoice Management System | Risk Queue, Fake BCA Login Page |
| Task List, Design Landing Page UI, Develop Auth flow | Check History, Fake BCA Login URL, Verify OTP Scam |
| Due: Apr 20, 2026, progress 80% | Checked: Dec 8, 2026, risk 80% |

---

## CATATAN PENGGUNAAN

- Kalau pakai **Google Stitch / Figma Make / v0**: pakai PROMPT UTAMA, tambahkan di akhir: "Generate as 3 separate mobile screens, Flutter-ready, Material 3, teal seed color #0F766E, Bahasa Indonesia content."
- Kalau pakai **image generator**: pakai PROMPT SINGKAT, hasilnya gambar referensi, bukan UI yang bisa diklik.
- Kalau mau langsung diterapkan ke Flutter yang sudah ada: warna dan layout di atas sudah cocok dengan `main.dart` saat ini (Material 3, seed teal, 5 tab). Yang berubah hanya gaya kartu (lebih rounded, bayangan lembut, background pastel) dan tambahan layar Welcome dengan robot.
