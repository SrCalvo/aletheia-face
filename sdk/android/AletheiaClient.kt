package com.aletheiaface.sdk

import java.io.BufferedReader
import java.io.InputStreamReader
import java.io.OutputStreamWriter
import java.net.HttpURLConnection
import java.net.URL
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject

enum class LivenessDecision { LIVE, SPOOF, UNCERTAIN }
enum class AttackType { NONE, PRINTED_PHOTO, SCREEN_REPLAY, STATIC_ATTACK, UNKNOWN }

data class LivenessMetrics(
    val textureScore: Double,
    val motionScore: Double,
    val screenGlareScore: Double,
    val borderScore: Double,
    val faceDetected: Boolean,
    val faceInOval: Boolean = false,
    val challengePassed: Boolean = false,
    val challengesCompleted: List<String> = emptyList()
)

data class AletheiaResult(
    val sessionId: String,
    val status: String,
    val liveness: LivenessData,
    val evidence: EvidenceData? = null
)

data class LivenessData(
    val result: LivenessDecision,
    val attackType: AttackType,
    val score: Double,
    val metrics: LivenessMetrics,
    val reasons: List<String>
)

data class EvidenceData(
    val referenceImageBase64: String?,
    val timestamp: String
)

class AletheiaClient(
    private val baseUrl: String = "http://10.0.2.2:8000",
    private val timeoutMs: Int = 15000
) {
    private val analyzeEndpoint = "${baseUrl.trimEnd('/')}/api/v1/liveness/analyze"
    private val sessionEndpoint = "${baseUrl.trimEnd('/')}/api/v1/liveness/session"

    suspend fun createSessionToken(): String = withContext(Dispatchers.IO) {
        val url = URL(sessionEndpoint)
        val conn = (url.openConnection() as HttpURLConnection).apply {
            requestMethod = "POST"
            connectTimeout = timeoutMs
            readTimeout = timeoutMs
            setRequestProperty("Accept", "application/json")
        }

        try {
            val responseCode = conn.responseCode
            if (responseCode !in 200..299) {
                throw IllegalStateException("Error al crear sesión Aletheia: HTTP $responseCode")
            }
            val body = BufferedReader(InputStreamReader(conn.inputStream)).readText()
            val json = JSONObject(body)
            json.getString("challengeToken")
        } finally {
            conn.disconnect()
        }
    }

    suspend fun analyzeSession(
        framesBase64: List<String>,
        challenges: List<String> = emptyList(),
        captureEvidence: Boolean = true,
        useSessionToken: Boolean = true
    ): AletheiaResult = withContext(Dispatchers.IO) {
        val token = if (useSessionToken) createSessionToken() else null
        val payload = JSONObject().apply {
            put("frames", JSONArray(framesBase64))
            put("captureEvidence", captureEvidence)
            put("challenges", JSONArray(challenges))
            if (token != null) put("challengeToken", token)
        }

        val url = URL(analyzeEndpoint)
        val conn = (url.openConnection() as HttpURLConnection).apply {
            requestMethod = "POST"
            connectTimeout = timeoutMs
            readTimeout = timeoutMs
            doOutput = true
            setRequestProperty("Content-Type", "application/json")
            setRequestProperty("Accept", "application/json")
        }

        try {
            OutputStreamWriter(conn.outputStream, "UTF-8").use { writer ->
                writer.write(payload.toString())
                writer.flush()
            }

            val responseCode = conn.responseCode
            if (responseCode !in 200..299) {
                val errorMsg = try {
                    BufferedReader(InputStreamReader(conn.errorStream)).readText()
                } catch (e: Exception) {
                    "HTTP $responseCode"
                }
                throw IllegalStateException("Error del servidor Aletheia ($responseCode): $errorMsg")
            }

            val body = BufferedReader(InputStreamReader(conn.inputStream)).readText()
            parseResult(JSONObject(body))
        } finally {
            conn.disconnect()
        }
    }

    private fun parseResult(json: JSONObject): AletheiaResult {
        val livenessObj = json.getJSONObject("liveness")
        val metricsObj = livenessObj.getJSONObject("metrics")

        val completedArray = metricsObj.optJSONArray("challengesCompleted")
        val completedList = mutableListOf<String>()
        if (completedArray != null) {
            for (i in 0 until completedArray.length()) {
                completedList.add(completedArray.getString(i))
            }
        }

        val reasonsArray = livenessObj.optJSONArray("reasons")
        val reasonsList = mutableListOf<String>()
        if (reasonsArray != null) {
            for (i in 0 until reasonsArray.length()) {
                reasonsList.add(reasonsArray.getString(i))
            }
        }

        val metrics = LivenessMetrics(
            textureScore = metricsObj.optDouble("textureScore", 0.0),
            motionScore = metricsObj.optDouble("motionScore", 0.0),
            screenGlareScore = metricsObj.optDouble("screenGlareScore", 0.0),
            borderScore = metricsObj.optDouble("borderScore", 0.0),
            faceDetected = metricsObj.optBoolean("faceDetected", false),
            faceInOval = metricsObj.optBoolean("faceInOval", false),
            challengePassed = metricsObj.optBoolean("challengePassed", false),
            challengesCompleted = completedList
        )

        val livenessData = LivenessData(
            result = try {
                LivenessDecision.valueOf(livenessObj.getString("result"))
            } catch (e: Exception) {
                LivenessDecision.UNCERTAIN
            },
            attackType = try {
                AttackType.valueOf(livenessObj.getString("attackType"))
            } catch (e: Exception) {
                AttackType.UNKNOWN
            },
            score = livenessObj.optDouble("score", 0.0),
            metrics = metrics,
            reasons = reasonsList
        )

        val evidenceObj = json.optJSONObject("evidence")
        val evidence = evidenceObj?.let {
            EvidenceData(
                referenceImageBase64 = it.optString("referenceImageBase64", null),
                timestamp = it.optString("timestamp", "")
            )
        }

        return AletheiaResult(
            sessionId = json.getString("sessionId"),
            status = json.getString("status"),
            liveness = livenessData,
            evidence = evidence
        )
    }
}
