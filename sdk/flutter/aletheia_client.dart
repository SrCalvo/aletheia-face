import 'dart:convert';
import 'dart:io';

enum LivenessDecision { LIVE, SPOOF, UNCERTAIN }
enum AttackType { NONE, PRINTED_PHOTO, SCREEN_REPLAY, STATIC_ATTACK, UNKNOWN }

class LivenessMetrics {
  final double textureScore;
  final double motionScore;
  final double screenGlareScore;
  final double borderScore;
  final bool faceDetected;
  final bool faceInOval;
  final bool challengePassed;
  final List<String> challengesCompleted;

  LivenessMetrics({
    required this.textureScore,
    required this.motionScore,
    required this.screenGlareScore,
    required this.borderScore,
    required this.faceDetected,
    this.faceInOval = false,
    this.challengePassed = false,
    this.challengesCompleted = const [],
  });

  factory LivenessMetrics.fromJson(Map<String, dynamic> json) {
    return LivenessMetrics(
      textureScore: (json['textureScore'] as num?)?.toDouble() ?? 0.0,
      motionScore: (json['motionScore'] as num?)?.toDouble() ?? 0.0,
      screenGlareScore: (json['screenGlareScore'] as num?)?.toDouble() ?? 0.0,
      borderScore: (json['borderScore'] as num?)?.toDouble() ?? 0.0,
      faceDetected: json['faceDetected'] as bool? ?? false,
      faceInOval: json['faceInOval'] as bool? ?? false,
      challengePassed: json['challengePassed'] as bool? ?? false,
      challengesCompleted: (json['challengesCompleted'] as List<dynamic>?)
              ?.map((e) => e.toString())
              .toList() ??
          [],
    );
  }
}

class LivenessData {
  final LivenessDecision result;
  final AttackType attackType;
  final double score;
  final LivenessMetrics metrics;
  final List<String> reasons;

  LivenessData({
    required this.result,
    required this.attackType,
    required this.score,
    required this.metrics,
    required this.reasons,
  });

  factory LivenessData.fromJson(Map<String, dynamic> json) {
    return LivenessData(
      result: LivenessDecision.values.firstWhere(
        (e) => e.name == json['result'],
        orElse: () => LivenessDecision.UNCERTAIN,
      ),
      attackType: AttackType.values.firstWhere(
        (e) => e.name == json['attackType'],
        orElse: () => AttackType.UNKNOWN,
      ),
      score: (json['score'] as num?)?.toDouble() ?? 0.0,
      metrics: LivenessMetrics.fromJson(
          json['metrics'] as Map<String, dynamic>? ?? {}),
      reasons: (json['reasons'] as List<dynamic>?)
              ?.map((e) => e.toString())
              .toList() ??
          [],
    );
  }
}

class EvidenceData {
  final String? referenceImageBase64;
  final String timestamp;

  EvidenceData({this.referenceImageBase64, required this.timestamp});

  factory EvidenceData.fromJson(Map<String, dynamic> json) {
    return EvidenceData(
      referenceImageBase64: json['referenceImageBase64'] as String?,
      timestamp: json['timestamp'] as String? ?? '',
    );
  }
}

class AletheiaResult {
  final String sessionId;
  final String status;
  final LivenessData liveness;
  final EvidenceData? evidence;

  AletheiaResult({
    required this.sessionId,
    required this.status,
    required this.liveness,
    this.evidence,
  });

  factory AletheiaResult.fromJson(Map<String, dynamic> json) {
    return AletheiaResult(
      sessionId: json['sessionId'] as String? ?? '',
      status: json['status'] as String? ?? '',
      liveness: LivenessData.fromJson(
          json['liveness'] as Map<String, dynamic>? ?? {}),
      evidence: json['evidence'] != null
          ? EvidenceData.fromJson(json['evidence'] as Map<String, dynamic>)
          : null,
    );
  }
}

class AletheiaClient {
  final String baseUrl;
  final Duration timeout;
  final HttpClient _httpClient = HttpClient();

  AletheiaClient({
    this.baseUrl = 'http://10.0.2.2:8000',
    this.timeout = const Duration(seconds: 15),
  });

  Future<String> createSessionToken() async {
    final uri = Uri.parse('${baseUrl.replaceAll(RegExp(r'/+$'), '')}/api/v1/liveness/session');
    final request = await _httpClient.postUrl(uri).timeout(timeout);
    request.headers.set('Accept', 'application/json');

    final response = await request.close().timeout(timeout);
    final responseBody = await response.transform(utf8.decoder).join();

    if (response.statusCode < 200 || response.statusCode >= 300) {
      throw HttpException('Error al crear sesión Aletheia: ${response.statusCode}');
    }

    final json = jsonDecode(responseBody) as Map<String, dynamic>;
    return json['challengeToken'] as String;
  }

  Future<AletheiaResult> analyzeSession({
    required List<String> framesBase64,
    List<String> challenges = const [],
    bool captureEvidence = true,
    bool useSessionToken = true,
  }) async {
    final token = useSessionToken ? await createSessionToken() : null;
    final uri = Uri.parse('${baseUrl.replaceAll(RegExp(r'/+$'), '')}/api/v1/liveness/analyze');
    final request = await _httpClient.postUrl(uri).timeout(timeout);
    request.headers.set('Content-Type', 'application/json');
    request.headers.set('Accept', 'application/json');

    final payload = jsonEncode({
      'frames': framesBase64,
      'captureEvidence': captureEvidence,
      'challenges': challenges,
      if (token != null) 'challengeToken': token,
    });

    request.add(utf8.encode(payload));
    final response = await request.close().timeout(timeout);
    final responseBody = await response.transform(utf8.decoder).join();

    if (response.statusCode < 200 || response.statusCode >= 300) {
      throw HttpException('Error del servidor Aletheia (${response.statusCode}): $responseBody');
    }

    final json = jsonDecode(responseBody) as Map<String, dynamic>;
    return AletheiaResult.fromJson(json);
  }
}
