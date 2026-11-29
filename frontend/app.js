const { normalizeMode, buildValidationPayload, buildPassagePayload } = window.SmartParkLogic;
const api = window.SmartParkApi;
const byId = id => document.getElementById(id);

const video = byId('camera-preview');
const motionCanvas = byId('motion-canvas');
const motionContext = motionCanvas.getContext('2d', { willReadFrequently: true });
const qrCanvas = byId('qr-canvas');
const qrContext = qrCanvas.getContext('2d', { willReadFrequently: true });
const result = byId('result');
const qrInput = byId('qr-token');
const deviceId = localStorage.getItem('smartpark-device-id') || `PHONE-${Math.random().toString(36).slice(2, 8).toUpperCase()}`;

let mode = normalizeMode(new URLSearchParams(location.search).get('gate'));
let stream;
let runId = 0;
let pendingAuthorization;
let audioContext;

localStorage.setItem('smartpark-device-id', deviceId);
byId('device-id').textContent = deviceId;

function setResult(message, kind = '') {
  result.textContent = message;
  result.className = `result ${kind}`.trim();
  byId('status-dot').className = `status-dot ${kind}`.trim();
}

function displayTemporaryTicket(ticketToken) {
  const ticketQr = byId('ticket-qr');
  ticketQr.innerHTML = '';
  byId('ticket-token').textContent = ticketToken;
  byId('ticket-panel').hidden = false;
  if (window.QRCode) {
    new QRCode(ticketQr, {
      text: ticketToken,
      width: 200,
      height: 200,
      correctLevel: QRCode.CorrectLevel.H
    });
  }
}

async function prepareAudio() {
  const AudioEngine = window.AudioContext || window.webkitAudioContext;
  if (!AudioEngine) return false;
  audioContext ??= new AudioEngine();
  if (audioContext.state === 'suspended') await audioContext.resume();
  return audioContext.state === 'running';
}

function playSignal(kind) {
  if (!audioContext || audioContext.state !== 'running') return;
  const start = audioContext.currentTime;
  const notes = kind === 'valid' ? [660, 880] : [220, 170];
  notes.forEach((frequency, index) => {
    const oscillator = audioContext.createOscillator();
    const gain = audioContext.createGain();
    const noteStart = start + index * 0.16;
    oscillator.type = kind === 'valid' ? 'sine' : 'square';
    oscillator.frequency.value = frequency;
    gain.gain.setValueAtTime(0.001, noteStart);
    gain.gain.exponentialRampToValueAtTime(0.22, noteStart + 0.02);
    gain.gain.exponentialRampToValueAtTime(0.001, noteStart + 0.13);
    oscillator.connect(gain).connect(audioContext.destination);
    oscillator.start(noteStart);
    oscillator.stop(noteStart + 0.14);
  });
}

function updateMode(nextMode) {
  stopCamera();
  mode = normalizeMode(nextMode);
  const isEntry = mode === 'entry';
  byId('entry-mode').setAttribute('aria-pressed', isEntry);
  byId('exit-mode').setAttribute('aria-pressed', !isEntry);
  byId('gate-title').textContent = isEntry ? 'Entrée du parking' : 'Sortie du parking';
  byId('gate-help').textContent = isEntry
    ? 'Vérifiez une réservation ou enregistrez une entrée sans réservation.'
    : 'Scannez le QR de réservation ou le ticket temporaire du client.';
  byId('walk-in-section').hidden = !isEntry;
  byId('ticket-panel').hidden = true;
  byId('payment-panel').hidden = true;
  history.replaceState({}, '', `?gate=${mode}`);
  setResult(`Borne ${isEntry ? 'd’entrée' : 'de sortie'} prête.`);
}

function stopCamera() {
  runId++;
  stream?.getTracks().forEach(track => track.stop());
  stream = undefined;
  video.srcObject = null;
  video.hidden = true;
  byId('stop-camera').hidden = true;
  byId('start-camera').disabled = false;
  byId('passage-panel').hidden = true;
  byId('step-number').textContent = '1';
  pendingAuthorization = undefined;
}

async function verifyQr(qrToken, activeRun = runId) {
  setResult('Vérification du QR et de la session…');
  const payload = buildValidationPayload({ mode, qrToken, deviceId });
  let response;
  try {
    response = await api.validate(payload);
  } catch (error) {
    playSignal('error');
    setResult(`Serveur indisponible · ${error.message}`, 'error');
    return false;
  }
  if (activeRun !== runId && stream) return false;

  if (!response.authorized) {
    playSignal('error');
    setResult(`Accès refusé · ${response.reason}`, 'error');
    return false;
  }

  pendingAuthorization = response;
  playSignal('valid');
  if (response.paymentRequired) {
    byId('payment-duration').textContent = `${response.durationMinutes} min (${response.billedHours} h facturée)`;
    byId('payment-rate').textContent = `${response.hourlyRate.toFixed(3)} TND / heure`;
    byId('payment-amount').textContent = `${response.amount.toFixed(3)} TND`;
    byId('payment-panel').hidden = false;
    byId('passage-panel').hidden = true;
    byId('step-number').textContent = '2';
    const paymentLabel = response.paymentReason === 'RESERVATION_OVERTIME'
      ? 'Réservation dépassée · Paiement des heures supplémentaires requis avant la sortie.'
      : 'Ticket valide · Paiement horaire requis avant la sortie.';
    setResult(paymentLabel, 'error');
    return true;
  }
  byId('passage-title').textContent = 'QR code accepté';
  byId('passage-panel').hidden = false;
  byId('step-number').textContent = '2';
  setResult(`QR valide · Place ${response.spaceId}. Attente du véhicule…`, 'ok');
  if (stream) detectPassage(activeRun);
  return true;
}

async function confirmPayment() {
  if (!pendingAuthorization?.paymentRequired) return;
  setResult('Confirmation du paiement…');
  try {
    const response = await api.confirmPayment({
      authorizationId: pendingAuthorization.authorizationId,
      deviceId,
      paidAt: new Date().toISOString()
    });
    if (!response.paid) throw new Error('Paiement refusé.');
    pendingAuthorization.paymentStatus = 'PAID';
    byId('payment-panel').hidden = true;
    byId('passage-title').textContent = 'Paiement validé';
    byId('passage-panel').hidden = false;
    playSignal('valid');
    setResult('Paiement validé · Attente du passage de la voiture à la sortie.', 'ok');
    if (stream) detectPassage(runId);
  } catch (error) {
    playSignal('error');
    setResult(`Paiement non confirmé · ${error.message}`, 'error');
  }
}

async function createWalkInEntry() {
  await prepareAudio();
  setResult('Vérification des places disponibles…');
  try {
    const response = await api.createWalkIn({
      gateType: 'ENTRY',
      deviceId,
      createdAt: new Date().toISOString()
    });
    if (!response.authorized) {
      playSignal('error');
      setResult(`Entrée refusée · ${response.reason}`, 'error');
      return;
    }
    pendingAuthorization = response;
    playSignal('valid');
    byId('payment-panel').hidden = true;
    displayTemporaryTicket(response.ticketToken);
    byId('passage-title').textContent = 'Ticket temporaire créé';
    byId('passage-panel').hidden = false;
    byId('step-number').textContent = '2';
    setResult(`Place ${response.spaceId} attribuée. Le client doit conserver son ticket QR.`, 'ok');
    if (stream) detectPassage(runId);
  } catch (error) {
    playSignal('error');
    setResult(`Serveur indisponible · ${error.message}`, 'error');
  }
}

async function recordPassage() {
  if (!pendingAuthorization) return;
  const authorization = pendingAuthorization;
  const payload = buildPassagePayload({
    mode,
    authorizationId: authorization.authorizationId,
    deviceId
  });
  try {
    await api.confirmPassage(payload);
    const entryLabel = authorization.accessType === 'WALK_IN'
      ? 'Entrée sans réservation enregistrée'
      : 'Entrée avec réservation enregistrée';
    const message = mode === 'entry'
      ? `Voiture détectée · ${entryLabel} · Place ${authorization.spaceId}.`
      : 'Voiture détectée · Sortie enregistrée · Session clôturée.';
    stopCamera();
    setResult(message, 'ok');
  } catch (error) {
    playSignal('error');
    setResult(`Passage non enregistré · ${error.message}`, 'error');
  }
}

async function detectPassage(activeRun) {
  await new Promise(resolve => setTimeout(resolve, 1000));
  if (activeRun !== runId || !pendingAuthorization) return;
  motionContext.drawImage(video, 0, 0, motionCanvas.width, motionCanvas.height);
  let previous = motionContext.getImageData(0, 0, motionCanvas.width, motionCanvas.height).data;
  let confirmations = 0;

  while (activeRun === runId && pendingAuthorization) {
    await new Promise(resolve => setTimeout(resolve, 180));
    if (activeRun !== runId || !pendingAuthorization) return;
    motionContext.drawImage(video, 0, 0, motionCanvas.width, motionCanvas.height);
    const current = motionContext.getImageData(0, 0, motionCanvas.width, motionCanvas.height).data;
    let changed = 0;
    for (let index = 0; index < current.length; index += 16) {
      const difference = Math.abs(current[index] - previous[index])
        + Math.abs(current[index + 1] - previous[index + 1])
        + Math.abs(current[index + 2] - previous[index + 2]);
      if (difference > 75) changed++;
    }
    confirmations = changed / (current.length / 16) > 0.12 ? confirmations + 1 : 0;
    previous = current;
    if (confirmations >= 2) await recordPassage();
  }
}

async function scanQr(detector, activeRun) {
  while (activeRun === runId && !pendingAuthorization) {
    let scannedToken;
    if (detector) {
      const codes = await detector.detect(video);
      scannedToken = codes[0]?.rawValue;
    } else if (window.jsQR && video.readyState >= HTMLMediaElement.HAVE_CURRENT_DATA) {
      qrCanvas.width = video.videoWidth || 640;
      qrCanvas.height = video.videoHeight || 480;
      qrContext.drawImage(video, 0, 0, qrCanvas.width, qrCanvas.height);
      const frame = qrContext.getImageData(0, 0, qrCanvas.width, qrCanvas.height);
      scannedToken = window.jsQR(frame.data, frame.width, frame.height, {
        inversionAttempts: 'attemptBoth'
      })?.data;
    }
    if (activeRun !== runId) return;
    if (scannedToken) {
      qrInput.value = scannedToken;
      if (await verifyQr(qrInput.value, activeRun)) return;
      await new Promise(resolve => setTimeout(resolve, 1200));
      setResult('QR refusé. Présentez un autre QR code.', 'error');
    }
    await new Promise(resolve => setTimeout(resolve, 160));
  }
}

async function startCamera() {
  await prepareAudio();
  if (!navigator.mediaDevices?.getUserMedia) {
    setResult('Caméra indisponible dans ce navigateur. Utilisez le test manuel.', 'error');
    return;
  }

  const activeRun = ++runId;
  byId('start-camera').disabled = true;
  byId('stop-camera').hidden = false;
  try {
    const detector = window.BarcodeDetector
      ? new BarcodeDetector({ formats: ['qr_code'] })
      : null;
    if (!detector && !window.jsQR) {
      throw new Error('Aucun lecteur QR disponible');
    }
    stream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: { ideal: 'environment' } },
      audio: false
    });
    if (activeRun !== runId) return stopCamera();
    video.srcObject = stream;
    video.hidden = false;
    await video.play();
    setResult('Placez le QR code devant la caméra.');
    await scanQr(detector, activeRun);
  } catch {
    stopCamera();
    setResult('Caméra inaccessible. Vérifiez son autorisation dans le navigateur.', 'error');
  }
}

byId('entry-mode').addEventListener('click', () => updateMode('entry'));
byId('exit-mode').addEventListener('click', () => updateMode('exit'));
byId('start-camera').addEventListener('click', startCamera);
byId('create-walk-in').addEventListener('click', createWalkInEntry);
byId('confirm-payment').addEventListener('click', confirmPayment);
byId('test-sound').addEventListener('click', async () => {
  if (await prepareAudio()) {
    playSignal('valid');
    setResult('Son activé. Vous devez entendre deux notes.', 'ok');
  } else {
    setResult('Le navigateur ne permet pas encore la lecture du son.', 'error');
  }
});
byId('stop-camera').addEventListener('click', () => {
  stopCamera();
  setResult('Caméra arrêtée.');
});
byId('simulate-passage').addEventListener('click', recordPassage);
byId('manual-form').addEventListener('submit', async event => {
  event.preventDefault();
  await prepareAudio();
  await verifyQr(qrInput.value);
});
byId('reset-demo').addEventListener('click', () => {
  stopCamera();
  api.reset();
  byId('ticket-panel').hidden = true;
  byId('payment-panel').hidden = true;
  byId('ticket-qr').innerHTML = '';
  byId('ticket-token').textContent = '';
  setResult('Scénario réinitialisé. La réservation P01 est de nouveau valide.');
});
window.addEventListener('pagehide', stopCamera);

updateMode(mode);

if ('serviceWorker' in navigator && location.protocol.startsWith('http')) {
  const localDevelopment = ['localhost', '127.0.0.1'].includes(location.hostname);
  if (localDevelopment) {
    navigator.serviceWorker.getRegistrations().then(registrations => {
      registrations.forEach(registration => registration.unregister());
    });
  } else {
    navigator.serviceWorker.register('service-worker.js?v=3').catch(() => {});
  }
}
