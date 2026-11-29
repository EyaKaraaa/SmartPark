(function exposeSmartParkApi(globalScope) {
  const config = globalScope.SMARTPARK_CONFIG;

  async function sendRequest(path, payload) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), config.requestTimeoutMs);
    try {
      const response = await fetch(`${config.apiBaseUrl}${path}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
        signal: controller.signal
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.reason || 'Erreur du serveur.');
      return data;
    } catch (error) {
      if (error.name === 'AbortError') throw new Error('Le serveur ne répond pas.');
      throw new Error(error.message || 'Connexion avec le serveur impossible.');
    } finally {
      clearTimeout(timeout);
    }
  }

  function useMock(method, payload) {
    return globalScope.SmartParkMockApi[method](payload);
  }

  const api = {
    validate: payload => config.backendMode === 'mock'
      ? useMock('validate', payload)
      : sendRequest('/api/access/validate', payload),
    createWalkIn: payload => config.backendMode === 'mock'
      ? useMock('createWalkIn', payload)
      : sendRequest('/api/access/walk-in', payload),
    confirmPayment: payload => config.backendMode === 'mock'
      ? useMock('confirmPayment', payload)
      : sendRequest('/api/access/payment', payload),
    confirmPassage: payload => config.backendMode === 'mock'
      ? useMock('confirmPassage', payload)
      : sendRequest('/api/access/passage', payload),
    reset: () => config.backendMode === 'mock' && useMock('reset'),
    currentState: () => config.backendMode === 'mock'
      ? useMock('currentState')
      : 'BACKEND'
  };

  globalScope.SmartParkApi = api;
})(window);
