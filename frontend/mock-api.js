(function exposeMockApi(globalScope) {
  const reservedStateKey = 'smartpark-reserved-state';
  const walkInKey = 'smartpark-walk-in-session';
  const authorizationPrefix = 'smartpark-authorization:';
  const config = globalScope.SMARTPARK_CONFIG;
  const wait = milliseconds => new Promise(resolve => setTimeout(resolve, milliseconds));
  const createId = prefix => `${prefix}-${crypto.randomUUID ? crypto.randomUUID() : Date.now()}`;

  function reservedState() {
    return sessionStorage.getItem(reservedStateKey) || 'RESERVED';
  }

  function getWalkIn() {
    const value = sessionStorage.getItem(walkInKey);
    return value ? JSON.parse(value) : null;
  }

  function saveAuthorization(authorizationId, data) {
    sessionStorage.setItem(`${authorizationPrefix}${authorizationId}`, JSON.stringify(data));
  }

  function calculatePayment(access) {
    const entryTimestamp = access.entryTime ? new Date(access.entryTime).getTime() : Date.now();
    const durationMinutes = Math.max(1, Math.ceil((Date.now() - entryTimestamp) / 60000));
    const billedHours = Math.max(1, Math.ceil(durationMinutes / config.billingStepMinutes));
    return {
      paymentRequired: true,
      paymentStatus: 'PENDING',
      durationMinutes,
      billedHours,
      hourlyRate: config.hourlyRateTnd,
      amount: billedHours * config.hourlyRateTnd
    };
  }

  function calculateReservationOvertime() {
    const durationMinutes = 75;
    const billedHours = Math.ceil(durationMinutes / config.billingStepMinutes);
    return {
      paymentRequired: true,
      paymentStatus: 'PENDING',
      paymentReason: 'RESERVATION_OVERTIME',
      durationMinutes,
      billedHours,
      hourlyRate: config.hourlyRateTnd,
      amount: billedHours * config.hourlyRateTnd
    };
  }

  function findAccess(qrToken) {
    if (qrToken === 'SPK1:DEMO-P01:EXPIRED') return { error: 'Réservation expirée.' };
    if (qrToken === 'SPK1:DEMO-P01:CANCELLED') return { error: 'Réservation annulée.' };
    if (qrToken === 'SPK1:DEMO-P01:VALID') {
      return { accessType: 'RESERVATION', state: reservedState(), spaceId: 'P01' };
    }
    if (qrToken === 'SPK1:DEMO-P01:OVERTIME') {
      return { accessType: 'RESERVATION', state: reservedState(), spaceId: 'P01', overtime: true };
    }
    const walkIn = getWalkIn();
    if (walkIn?.ticketToken === qrToken) return { ...walkIn, accessType: 'WALK_IN' };
    return { error: 'QR code inconnu.' };
  }

  async function validate(payload) {
    await wait(350);
    const access = findAccess(payload.qrToken);
    if (access.error) return { authorized: false, reason: access.error };
    if (payload.gateType === 'ENTRY' && !['RESERVED', 'CREATED'].includes(access.state)) {
      return { authorized: false, reason: 'Entrée déjà enregistrée ou session clôturée.' };
    }
    if (payload.gateType === 'EXIT' && access.state !== 'INSIDE') {
      return { authorized: false, reason: 'Aucune entrée active pour ce ticket.' };
    }

    const authorizationId = createId('AUTH');
    let payment = { paymentRequired: false, paymentStatus: 'PAID' };
    if (payload.gateType === 'EXIT' && access.accessType === 'WALK_IN') {
      payment = { ...calculatePayment(access), paymentReason: 'WALK_IN_HOURLY' };
    } else if (payload.gateType === 'EXIT' && access.accessType === 'RESERVATION' && access.overtime) {
      payment = calculateReservationOvertime();
    }
    saveAuthorization(authorizationId, {
      accessType: access.accessType,
      gateType: payload.gateType,
      ticketToken: payload.qrToken,
      ...payment,
      paid: !payment.paymentRequired
    });
    return {
      authorized: true,
      authorizationId,
      accessType: access.accessType,
      reservationId: access.accessType === 'RESERVATION' ? 'RES-2026-0001' : null,
      spaceId: access.spaceId,
      ...payment
    };
  }

  async function createWalkIn() {
    await wait(350);
    const existing = getWalkIn();
    if (existing && existing.state !== 'CLOSED') {
      return { authorized: false, reason: 'Une visite sans réservation est déjà active dans la démo.' };
    }

    const sessionId = createId('WALKIN');
    const ticketToken = `SPK1:WALKIN:${sessionId}`;
    const authorizationId = createId('AUTH');
    const session = {
      sessionId,
      ticketToken,
      state: 'CREATED',
      spaceId: 'P02',
      entryTime: null,
      exitTime: null,
      paymentStatus: 'PENDING'
    };
    sessionStorage.setItem(walkInKey, JSON.stringify(session));
    saveAuthorization(authorizationId, {
      accessType: 'WALK_IN',
      gateType: 'ENTRY',
      ticketToken
    });
    return {
      authorized: true,
      authorizationId,
      accessType: 'WALK_IN',
      sessionId,
      ticketToken,
      spaceId: session.spaceId
    };
  }

  async function confirmPayment(payload) {
    await wait(250);
    const key = `${authorizationPrefix}${payload.authorizationId}`;
    const saved = sessionStorage.getItem(key);
    if (!saved) throw new Error('Autorisation de paiement introuvable.');
    const authorization = JSON.parse(saved);
    if (!authorization.paymentRequired) return { paid: true, paymentStatus: 'PAID' };
    sessionStorage.setItem(key, JSON.stringify({ ...authorization, paid: true, paymentStatus: 'PAID' }));
    return {
      paid: true,
      paymentStatus: 'PAID',
      amount: authorization.amount
    };
  }

  async function confirmPassage(payload) {
    await wait(250);
    const saved = sessionStorage.getItem(`${authorizationPrefix}${payload.authorizationId}`);
    if (!saved) throw new Error('Autorisation introuvable ou expirée.');
    const authorization = JSON.parse(saved);
    if (authorization.gateType === 'EXIT' && authorization.paymentRequired && !authorization.paid) {
      throw new Error('Le paiement doit être confirmé avant la sortie.');
    }
    const nextState = payload.gateType === 'ENTRY' ? 'INSIDE' : 'CLOSED';

    if (authorization.accessType === 'RESERVATION') {
      sessionStorage.setItem(reservedStateKey, nextState);
    } else {
      const walkIn = getWalkIn();
      const updated = payload.gateType === 'ENTRY'
        ? { ...walkIn, state: nextState, entryTime: new Date().toISOString() }
        : {
            ...walkIn,
            state: nextState,
            exitTime: new Date().toISOString(),
            durationMinutes: authorization.durationMinutes,
            billedHours: authorization.billedHours,
            hourlyRate: authorization.hourlyRate,
            amount: authorization.amount,
            paymentStatus: 'PAID'
          };
      sessionStorage.setItem(walkInKey, JSON.stringify(updated));
    }
    sessionStorage.removeItem(`${authorizationPrefix}${payload.authorizationId}`);
    return { recorded: true, status: nextState };
  }

  function reset() {
    sessionStorage.removeItem(reservedStateKey);
    sessionStorage.removeItem(walkInKey);
    Object.keys(sessionStorage)
      .filter(key => key.startsWith(authorizationPrefix))
      .forEach(key => sessionStorage.removeItem(key));
  }

  function currentState() {
    return { reservation: reservedState(), walkIn: getWalkIn()?.state || 'NONE' };
  }

  globalScope.SmartParkMockApi = {
    validate,
    createWalkIn,
    confirmPayment,
    confirmPassage,
    reset,
    currentState
  };
})(window);
