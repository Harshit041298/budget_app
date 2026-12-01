import Foundation
import SwiftData
import BillCore

/// Shares a small summary with Daily Flow (the routines app) through an App Group on this iPhone:
/// upcoming recurring bills and when Bill Insights was last opened. Nothing leaves the device.
enum DailyFlowBridge {
    static let appGroup = "group.com.harshitkumawat.shared"
    static let fileName = "bill-insights-bridge.json"

    struct Bill: Encodable {
        let key: String
        let merchant: String
        let amount: Double
        let due: String
        let cadence: String
    }

    struct Day: Encodable {
        let date: String
        let spent: Double
        let dining: Double
    }

    struct Payload: Encodable {
        let version = 1
        let updatedAt: String
        let lastOpened: String
        let bills: [Bill]
        let days: [Day]
    }

    @MainActor
    static func write(context: ModelContext, now: Date = Date()) {
        guard let folder = FileManager.default.containerURL(forSecurityApplicationGroupIdentifier: appGroup) else { return }
        let facts = AppData.facts(context: context)
        let day = DateFormatter()
        day.calendar = Calendar(identifier: .gregorian)
        day.locale = Locale(identifier: "en_US_POSIX")
        day.timeZone = .current
        day.dateFormat = "yyyy-MM-dd"
        let iso = ISO8601DateFormatter()

        let bills = SpendingAnalytics.recurring(facts, now: now)
            .filter { $0.nextExpected > now.addingTimeInterval(-86_400) && $0.nextExpected < now.addingTimeInterval(21 * 86_400) }
            .map { Bill(key: MerchantNormalizer.key(for: $0.merchant), merchant: $0.merchant,
                        amount: ($0.typicalAmount * 100).rounded() / 100,
                        due: day.string(from: $0.nextExpected), cadence: $0.cadence.rawValue) }

        let cal = Calendar.current
        let days: [Day] = (0..<14).compactMap { offset in
            guard let d = cal.date(byAdding: .day, value: -offset, to: cal.startOfDay(for: now)) else { return nil }
            let todays = facts.filter { $0.countsAsSpending && !$0.isCredit && cal.isDate($0.date, inSameDayAs: d) }
            return Day(date: day.string(from: d),
                       spent: (todays.reduce(0) { $0 + $1.amount } * 100).rounded() / 100,
                       dining: (todays.filter { $0.category == .dining }.reduce(0) { $0 + $1.amount } * 100).rounded() / 100)
        }

        let payload = Payload(updatedAt: iso.string(from: now), lastOpened: iso.string(from: now), bills: bills, days: days)
        guard let data = try? JSONEncoder().encode(payload) else { return }
        try? data.write(to: folder.appendingPathComponent(fileName), options: [.atomic, .completeFileProtectionUntilFirstUserAuthentication])
    }
}
