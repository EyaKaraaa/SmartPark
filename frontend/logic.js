(function exposeSmartParkLogic(globalScope) {
  const validModes = new Set(['entry', 'exit']);

  function normalizeMode(value) {
    return validModes.has(value) ? value : 'entry';
  }

  function normalizeQrToken(value) {
    return String(value ?? '').trim();
  }

  function buildValidationPayload({ mode, qrToken, deviceId, scannedAt = new Date().toISOString() }) {
    return {
      gateType: normalizeMode(mode).toUpperCase(),
      qrToken: normalizeQrToken(qrToken),
      deviceId,
      scannedAt
    };
  }

  function buildPassagePayload({ mode, authorizationId, deviceId, detectedAt = new Date().toISOString() }) {
    return {
      gateType: normalizeMode(mode).toUpperCase(),
      authorizationId,
      deviceId,
      detectedAt
    };
  }

  const api = { normalizeMode, normalizeQrToken, buildValidationPayload, buildPassagePayload };
  globalScope.SmartParkLogic = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})(typeof window === 'undefined' ? globalThis : window);
