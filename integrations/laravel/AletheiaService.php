<?php

declare(strict_types=1);

namespace Aletheia\Integrations\Laravel;

use Illuminate\Support\Facades\Http;
use UnexpectedValueException;

final class AletheiaService
{
    private string $endpoint;

    public function __construct(?string $baseUrl = null)
    {
        $baseUrl ??= config('services.aletheia.url', 'http://127.0.0.1:8000');
        $this->endpoint = rtrim((string) $baseUrl, '/') . '/api/v1/liveness/analyze';
    }

    /**
     * @param array<int, string> $frames Base64 strings or image Data URLs
     * @param array<int, string> $challenges
     * @return array<string, mixed>
     */
    public function analyzeLiveness(array $frames, array $challenges = []): array
    {
        $response = Http::acceptJson()
            ->timeout(20)
            ->post($this->endpoint, [
                'frames' => $frames,
                'captureEvidence' => false,
                'challenges' => $challenges,
            ])
            ->throw();

        $payload = $response->json();
        if (!is_array($payload)) {
            throw new UnexpectedValueException('Aletheia returned a non-JSON response.');
        }

        return $payload;
    }
}
