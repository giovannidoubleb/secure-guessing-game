# Ripe 🥑

Scan your food → see the nutrients and how many days it has left → get recipes that use it up before it spoils.
Includes a hands-free **voice mode** and a squishy, **pokeable orb** that reacts to your voice.

| | |
|---|---|
| ![](store/appstore-1-home.png) | ![](store/appstore-2-scan-result.png) |
| ![](store/appstore-3-pantry.png) | ![](store/appstore-4-recipes.png) |

## What's inside

```
ripe/
├── server.js            Node backend: serves the app + calls Claude (vision + structured JSON)
├── public/              The app (no build step)
│   ├── index.html       Screens: Home · Scan · Food · Recipes · Voice + bottom sheet
│   ├── styles.css       Dark, mobile-first design system
│   ├── orb.js           Canvas orb: jelly physics, poke, face, voice-reactive
│   ├── app.js           Camera, scanning, pantry, recipes, voice (Web Speech API)
│   ├── demo.js          Offline demo data – app works with no API key
│   ├── config.js        RIPE_API_BASE for native builds
│   ├── sw.js / manifest.webmanifest   PWA install + offline shell
│   └── icons/           App icon (SVG master + PNGs)
├── store/               App Store / Play screenshots, 1024 icon, feature graphic
├── tools/render-assets.mjs   Regenerates icons + store images (Playwright)
└── capacitor.config.json     Wrap as native iOS/Android app
```

## Run it

```bash
cd ripe
npm install
ANTHROPIC_API_KEY=sk-ant-... npm start     # http://localhost:8787
```

With no key it runs in **demo mode** (an orange "Demo" badge shows and scans return sample foods), so you can try the UI right away.
Camera and mic need HTTPS or `localhost`.

The AI runs on the server so **your API key never ships inside the app**. Endpoints:

| Route | Does |
|---|---|
| `POST /api/scan` | photo → items, nutrition, micronutrients, days left, storage, spoilage signs, 3 recipes |
| `POST /api/recipes` | pantry → 4 recipes that use the soonest-expiring items first |
| `POST /api/assistant` | voice/text question + pantry → short spoken reply |

Model: `claude-opus-5-5` (override with `RIPE_MODEL`). Server-side refusal fallback is enabled (`fallbacks: "default"`).

## Ship to the App Store & Google Play

1. Deploy `server.js` somewhere with HTTPS (Render, Fly, Railway, Cloud Run…) and set `ANTHROPIC_API_KEY`.
   Set `RIPE_CORS_ORIGIN` to `capacitor://localhost` (iOS) / `https://localhost` (Android) or leave `*`.
2. Put that URL in `public/config.js` → `window.RIPE_API_BASE = "https://your-backend"`.
3. Wrap with Capacitor:
   ```bash
   npm i @capacitor/core @capacitor/cli @capacitor/ios @capacitor/android
   npx cap add ios && npx cap add android
   npx cap sync
   npx cap open ios        # Xcode → Archive → App Store Connect
   npx cap open android    # Android Studio → Build → Generate Signed Bundle
   ```
4. Add permission strings:
   - iOS `Info.plist`: `NSCameraUsageDescription`, `NSMicrophoneUsageDescription`, `NSSpeechRecognitionUsageDescription`
   - Android `AndroidManifest.xml`: `CAMERA`, `RECORD_AUDIO`, `INTERNET`
5. Upload the store images in `store/`:
   - `app-icon-1024.png` – App Store icon / Play hi-res icon (resize to 512 for Play)
   - `appstore-*.png` – 1290×2796 (iPhone 6.7") screenshots, also fine for Play
   - `play-feature-graphic.png` – 1024×500 Play feature graphic

> **Voice note:** speech recognition in a native WebView is limited (especially on iOS WKWebView). For the store builds, swap
> `SpeechRecognition` for the `@capacitor-community/speech-recognition` plugin. The text box in voice mode works everywhere as a fallback.

Regenerate images after UI changes: `npm run icons`.
