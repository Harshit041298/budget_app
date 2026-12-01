# Bill Insights: notes for Claude sessions

A private iPhone budgeting app (SwiftUI + SwiftData, iOS 26) for a user in Canada with CIBC accounts.
It imports CIBC CSV and PDF statements, Amazon order history, receipts and Apple Pay taps. It then
categorises transactions and shows insights. The app is installed through TestFlight, and there is no Mac:
all builds run in GitHub Actions.

## Layout
- `BillInsights/`: app target. The Xcode project uses a folder-synchronised group, so new files are picked up automatically.
  - `App/`: entry point, shared `AppData.container` (SwiftData schema list lives here).
  - `Models/`: SwiftData models (`LedgerEntry`, `ImportedDocument`, `MerchantRule`, `CategoryBudget`,
    `CustomCategory`, `Account`, `TransactionRule`, `ChatThread`) and `CategoryCatalog`.
  - `Services/`: import pipeline, PDF/OCR text extraction, alerts, category learning, privacy/redaction.
  - `Intelligence/`: Apple Foundation Models wrapper (`LocalLLM`), categoriser, `CloudAI` (Claude via raw HTTPS),
    `ClaudeAgent` (tool-use loop with read-only tools + `propose_changes`), `ChangeProposals`.
  - `Intents/`: App Intents (Log Purchase for the Shortcuts Wallet "Transaction" automation, Siri spending).
  - `Views/`: SwiftUI screens.
- `Packages/BillCore/`: Foundation-only logic with XCTest tests: parsers, merchants, analytics, savings
  planner, `AskEngine`, `AskContextBuilder`, `LiveMatcher`, `Redactor`. Put testable logic here.

## Build and release
- `.github/workflows/build.yml`: runs `swift test` for BillCore, then an unsigned iOS build. Every push triggers it.
- `.github/workflows/testflight.yml`: makes a SIGNED archive (automatic signing, so the App Group entitlement in
  `Config/BillInsights.entitlements` is embedded), then exports and uploads to TestFlight with App Store Connect API
  secrets (`APPLE_TEAM_ID`, `ASC_KEY_ID`, `ASC_ISSUER_ID`, `ASC_KEY_P8`). Automatic signing needs a registered device;
  `.github/scripts/ensure_device.py` adds a "CI placeholder" if there is none, and `.github/scripts/cleanup_dev_certs.py` revokes the throwaway "Created via API" development certificates each run creates. It runs on pushes to `main` and to `claude/iphone-bill-insights-app-au9ipk`.
- Swift can't be compiled in the Linux container. Push, then check the Actions logs for `error:` lines.
- Swift 5 language mode with minimal concurrency checking. Things that use `LocalLLM`/`CloudAI` must be `@MainActor`.
- Bundle ID: `com.harshitkumawat.billinsights`.
- App Store Connect rejects App Intent titles or descriptions that contain the word "Apple" (ITMS-90626).

## Daily Flow link
- `Services/DailyFlowBridge` writes `bill-insights-bridge.json` (upcoming recurring bills for 21 days, 14 days of
  daily spend, last opened) into the App Group `group.com.harshitkumawat.shared` each time the app becomes active.
  Daily Flow (`harshit041298/daily_flow`) reads it on the same iPhone. Nothing leaves the device.

## Product rules
- Privacy first. Data lives only in the on-device database. Card and account numbers, SINs, phones, emails and postal
  codes are redacted before storage (`Redactor`). Statement text is not kept by default.
- Claude is opt-in (Settings → Cloud AI, key in Keychain, monthly spend cap). It only sees tool results passed
  through `Redactor.forCloud`. It can propose category changes, but only the user applies them (with undo).
- Never suggest cutting rent/housing, insurance, utilities or health costs.
- Saved chats decode older JSON. New `ChatMessage` fields must be optional.
