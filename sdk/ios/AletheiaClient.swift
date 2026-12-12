import Foundation

public enum LivenessDecision: String, Codable {
    case live = "LIVE"
    case spoof = "SPOOF"
    case uncertain = "UNCERTAIN"
}

public enum AttackType: String, Codable {
    case none = "NONE"
    case printedPhoto = "PRINTED_PHOTO"
    case screenReplay = "SCREEN_REPLAY"
    case staticAttack = "STATIC_ATTACK"
    case unknown = "UNKNOWN"
}

public struct LivenessMetrics: Codable {
    public let textureScore: Double
    public let motionScore: Double
    public let screenGlareScore: Double
    public let borderScore: Double
    public let faceDetected: Bool
    public let faceInOval: Bool?
    public let challengePassed: Bool?
    public let challengesCompleted: [String]?
}

public struct LivenessData: Codable {
    public let result: LivenessDecision
    public let attackType: AttackType
    public let score: Double
    public let metrics: LivenessMetrics
    public let reasons: [String]
}

public struct EvidenceData: Codable {
    public let referenceImageBase64: String?
    public let timestamp: String
}

public struct AletheiaResult: Codable {
    public let sessionId: String
    public let status: String
    public let liveness: LivenessData
    public let evidence: EvidenceData?
}

private struct SessionTokenResponse: Codable {
    let challengeToken: String
    let expiresInSeconds: Int
}

private struct AnalyzePayload: Encodable {
    let frames: [String]
    let captureEvidence: Bool
    let challenges: [String]
    let challengeToken: String?
}

public final class AletheiaClient {
    public var baseUrl: String
    public var timeoutInterval: TimeInterval

    public init(baseUrl: String = "http://127.0.0.1:8000", timeoutInterval: TimeInterval = 15.0) {
        self.baseUrl = baseUrl.trimmingCharacters(in: CharacterSet(charactersIn: "/"))
        self.timeoutInterval = timeoutInterval
    }

    public func createSessionToken() async throws -> String {
        guard let url = URL(string: "\(baseUrl)/api/v1/liveness/session") else {
            throw URLError(.badURL)
        }

        var request = URLRequest(url: url)
        request.httpMethod = "POST"
        request.timeoutInterval = timeoutInterval
        request.setValue("application/json", forHTTPHeaderField: "Accept")

        let (data, response) = try await URLSession.shared.data(for: request)
        guard let httpResponse = response as? HTTPURLResponse, (200...299).contains(httpResponse.statusCode) else {
            throw URLError(.badServerResponse)
        }

        let sessionResponse = try JSONDecoder().decode(SessionTokenResponse.self, from: data)
        return sessionResponse.challengeToken
    }

    public func analyzeSession(
        framesBase64: [String],
        challenges: [String] = [],
        captureEvidence: Bool = true,
        useSessionToken: Bool = true
    ) async throws -> AletheiaResult {
        let token = useSessionToken ? try await createSessionToken() : nil
        guard let url = URL(string: "\(baseUrl)/api/v1/liveness/analyze") else {
            throw URLError(.badURL)
        }

        var request = URLRequest(url: url)
        request.httpMethod = "POST"
        request.timeoutInterval = timeoutInterval
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.setValue("application/json", forHTTPHeaderField: "Accept")

        let payload = AnalyzePayload(
            frames: framesBase64,
            captureEvidence: captureEvidence,
            challenges: challenges,
            challengeToken: token
        )
        request.httpBody = try JSONEncoder().encode(payload)

        let (data, response) = try await URLSession.shared.data(for: request)
        guard let httpResponse = response as? HTTPURLResponse, (200...299).contains(httpResponse.statusCode) else {
            throw URLError(.badServerResponse)
        }

        return try JSONDecoder().decode(AletheiaResult.self, from: data)
    }
}
