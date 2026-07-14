import { createContext, useContext, useEffect, useState } from "react";

const GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions";
const GROQ_API_KEY = import.meta.env.VITE_GROQ_API_KEY || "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";
const GROQ_MODEL = "llama-3.3-70b-versatile";

const MANGISOZ_TTS_API_URL = "https://mangisoz.nu.edu.kz/backend/api/v1/tts/audio";
const MANGISOZ_TTS_API_KEY = "ak_EaHGSZ_6oCV2DzAVET455FuHHIDSDpKvaCrmwm6REAw";

const MANGISOZ_STT_API_KEY = "ak_vQ8znAxC0AITAbrlCWWqDEzciePmMDYKt2J0Ut4pdNk";

const ELEVENLABS_API_KEY = import.meta.env.VITE_ELEVENLABS_API_KEY || "2b27a57c7b941f343b4295bc6774291a6196620dbbcc90e060523f90e9b8c2c5";
const ELEVENLABS_VOICES = {
  male:   "IRHApOXLvnW57QJPQH2P",
  female: "tnSpp4vdxKPjI9w0GnoV",
};

const AVATAR_VOICE_OVERRIDES = {
  '/models/avatar.glb': 'yl2ZDV1MzN4HbQJbMihG',
};

const ChatContext = createContext();

const detectLanguage = (text) => {
  const hasCyrillic = /[Ѐ-ӿ]/.test(text);
  if (!hasCyrillic) return 'en';
  const hasKazakh = /[әғқңөұүһі]/i.test(text);
  return hasKazakh ? 'kk' : 'ru';
};

// Question-language detection is INDEPENDENT of the UI language toggle.
// If the user types Russian but the UI is on Kazakh, we still want the
// LLM to answer in Russian. See rag_server/app.py::detect_question_lang.
const detectQuestionLang = (text) => {
  if (/[әғқңөұүһі]/i.test(text || '')) return 'kk';
  if (/[Ѐ-ӿ]/.test(text || '')) return 'ru';
  return 'en';
};

// Short-circuit for small talk, greetings, thanks and generally-off-topic
// chatter. Without this, "как дела" gets vector-matched to random law
// articles and the LLM dutifully lectures the user about state immunity.
// Deterministic regex — no LLM cost, no RAG cost, instant reply.
const SMALL_TALK_PATTERNS = [
  // Greetings
  /^(привет|прив|здравствуй(те)?|здорово|добр(ый|ое) (день|утро|вечер)|салют|хай|йо|хеллоу)[\s!?.,]*$/i,
  /^(сәлем|сәлеметсіз бе|қайырлы (күн|таң|кеш)|ассалаумағалейкум)[\s!?.,]*$/i,
  /^(hi|hello|hey|yo|good (morning|afternoon|evening|day)|greetings|sup|howdy)[\s!?.,]*$/i,
  // "How are you" / "what's up"
  /^(как (дела|жизнь|ты|вы)|как оно|чё как|что нового|как поживаешь)[\s?!.,]*$/i,
  /^(қалайсы(ң|з)|қалың қалай|не істеп жатырсы(ң|з)|жағдай(ың|ыңыз) қалай)[\s?!.,]*$/i,
  /^(how('?s| are| is) (it |you |things )?(going|doing)?|what'?s up|how goes it)[\s?!.,]*$/i,
  // Thanks / goodbye
  /^(спасибо|благодарю|мерси|пасиб|thanks|thank you|ta|cheers|рахмет|рақмет)[\s!?.,]*$/i,
  /^(пока|до свидания|прощай|увидимся|bye|goodbye|see you|later|сау бол(ыңыз)?|қош бол(ыңыз)?)[\s!?.,]*$/i,
  // "Who are you" / "what can you do"
  /^(кто ты|ты кто|как тебя зовут|что ты умеешь|что ты можешь|что ты делаешь|расскажи о себе)[\s?!.,]*$/i,
  /^(сен кімсі(ң|з)|аты(ң|ңыз) кім|не істей аласы(ң|з)|өзің туралы айт)[\s?!.,]*$/i,
  /^(who are you|what('?s| is) your name|what can you do|tell me about yourself)[\s?!.,]*$/i,
  // Tests / gibberish / one-worders
  /^(тест|test|проверка|check|hello world|ping|123|abc|asdf)[\s!?.,]*$/i,
];

const isSmallTalk = (text) => {
  const t = (text || '').trim();
  if (!t) return false;
  if (t.length <= 3) return true;                   // "ok", "хай", "да"
  if (!/[\s]/.test(t) && t.length < 8) return true; // single short word
  return SMALL_TALK_PATTERNS.some((r) => r.test(t));
};

const SMALL_TALK_REPLY = {
  kk: 'Сәлеметсіз бе! Мен ҚР заңдары бойынша кеңесшімін. Құқығыңыз, еңбек, салық, ІП тіркеу немесе басқа заңдық сұрақ бойынша не сұрағыңыз келеді?',
  ru: 'Здравствуйте! Я — консультант по законам Республики Казахстан. Задайте вопрос о своих правах, трудовом, налоговом или гражданском праве — я отвечу со ссылкой на конкретную статью.',
  en: 'Hi! I am a legal assistant for the laws of the Republic of Kazakhstan. Ask me about your rights, labour, tax, business registration or any other legal question — I will answer with a citation to the exact article.',
};

const generateLipsync = (text, duration) => {
  const words = text.split(/\s+/);
  const visemes = ['A', 'B', 'C', 'D', 'E', 'F'];
  const mouthCues = [];
  const timePerWord = duration / words.length;

  words.forEach((word, index) => {
    const start = index * timePerWord;
    const end = start + timePerWord;
    const viseme = visemes[index % visemes.length];
    mouthCues.push({
      start: parseFloat(start.toFixed(2)),
      end: parseFloat(end.toFixed(2)),
      value: viseme
    });
  });

  return { mouthCues };
};

const requestTTSForLang = async (text, lang, gender, avatarPath) => {
  if (lang === 'kk') {
    const params = new URLSearchParams();
    params.append('text', text);
    params.append('lang', lang);
    params.append('speaker', gender);
    const res = await fetch(MANGISOZ_TTS_API_URL, {
      method: "POST",
      headers: {
        "X-API-Key": MANGISOZ_TTS_API_KEY,
        "Content-Type": "application/x-www-form-urlencoded",
      },
      body: params.toString(),
    });
    if (!res.ok) {
      const errorText = await res.text();
      throw new Error(`MangiSoz TTS failed: ${res.status} - ${errorText}`);
    }
    return res.blob();
  }

  const voiceId = (avatarPath && AVATAR_VOICE_OVERRIDES[avatarPath])
    || ELEVENLABS_VOICES[gender]
    || ELEVENLABS_VOICES.female;
  const res = await fetch(`https://api.elevenlabs.io/v1/text-to-speech/${voiceId}`, {
    method: "POST",
    headers: {
      "xi-api-key": ELEVENLABS_API_KEY,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      text,
      model_id: "eleven_multilingual_v2",
    }),
  });
  if (!res.ok) {
    const errorText = await res.text();
    throw new Error(`ElevenLabs TTS failed: ${res.status} - ${errorText}`);
  }
  return res.blob();
};

export const ChatProvider = ({ children }) => {
  const [error, setError] = useState(null);
  const [language, setLanguage] = useState('kk');
  const [voiceGender, setVoiceGender] = useState('female');
  const [selectedAvatar, setSelectedAvatar] = useState('/models/avatar.glb');
  const [useRAG, setUseRAG] = useState(true);
  const [messages, setMessages] = useState([]);
  const [message, setMessage] = useState();
  const [loading, setLoading] = useState(false);
  const [cameraZoomed, setCameraZoomed] = useState(false);
  const [performanceMetrics, setPerformanceMetrics] = useState(null);
  const [sttTime, setSttTime] = useState(0);
  const [chatHistory, setChatHistory] = useState([]);

  const chat = async (message, userLanguage = language, voiceSttTime = null) => {
    setLoading(true);
    setError(null);
    console.log('Chat called with message:', message, 'language:', userLanguage);
    console.log('Voice STT time passed:', voiceSttTime);
    console.log('Current STT time state:', sttTime);

    const userMessage = {
      role: 'user',
      text: message,
      timestamp: new Date().toISOString()
    };
    setChatHistory(prev => [...prev, userMessage]);

    const startTime = performance.now();
    const currentSttTime = voiceSttTime !== null ? voiceSttTime : sttTime;

    const metrics = {
      totalTime: 0,
      ragTime: 0,
      oylanTime: 0,
      mangiSozTime: 0,
      sttTime: parseFloat(currentSttTime) || 0,
      audioDuration: 0
    };

    console.log('Metrics initialized with STT time:', metrics.sttTime);

    // Small-talk short-circuit: greetings / thanks / "how are you" / random
    // one-worders should NOT hit RAG — the retriever would happily match
    // them against random articles and the LLM would answer accordingly.
    if (isSmallTalk(message)) {
      const stLang = detectQuestionLang(message) === 'kk'
        ? 'kk'
        : detectQuestionLang(message) === 'ru' || userLanguage === 'ru'
          ? 'ru'
          : userLanguage === 'kk' ? 'kk' : 'en';
      const stReply = SMALL_TALK_REPLY[stLang] || SMALL_TALK_REPLY.en;
      console.log(`💬 Small-talk short-circuit → ${stLang} reply, skipping RAG + LLM`);

      try {
        const stTtsStart = performance.now();
        const stBlob = await requestTTSForLang(stReply, stLang, voiceGender, selectedAvatar);
        const stAudioUrl = URL.createObjectURL(stBlob);

        metrics.mangiSozTime = ((performance.now() - stTtsStart) / 1000).toFixed(2);
        metrics.oylanTime = '0.00';
        metrics.ragTime = '0.00';
        metrics.totalTime = ((performance.now() - startTime) / 1000).toFixed(2);
        setPerformanceMetrics(metrics);

        const words = stReply.split(/\s+/).length;
        const estimatedDuration = (words / 150) * 60;

        setChatHistory((prev) => [
          ...prev,
          { role: 'assistant', text: stReply, timestamp: new Date().toISOString() },
        ]);
        setMessages((msgs) => [
          ...msgs,
          {
            id: Date.now() + Math.random(),
            text: stReply,
            audioUrl: stAudioUrl,
            useTTS: true,
            animation: 'Talking_1',
            facialExpression: 'smile',
            lipsync: generateLipsync(stReply, estimatedDuration),
            estimatedDuration,
          },
        ]);
      } catch (e) {
        console.warn('Small-talk TTS failed, showing text only:', e);
        setChatHistory((prev) => [
          ...prev,
          { role: 'assistant', text: stReply, timestamp: new Date().toISOString() },
        ]);
      } finally {
        setLoading(false);
      }
      return;
    }

    try {
      let ragContext = "";
      let ragUrgency = { level: "normal", category: "none", confidence: 0 };
      let ragPromptAddendum = "";
      if (useRAG) {
        try {
          const ragStart = performance.now();
          const ragResponse = await fetch("/rag", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ question: message, n_results: 5 }),
          });
          const ragMs = Math.round(performance.now() - ragStart);
          metrics.ragTime = (ragMs / 1000).toFixed(2);

          if (ragResponse.ok) {
            const ragData = await ragResponse.json();
            ragContext = ragData.context || "";
            ragUrgency = ragData.urgency || ragUrgency;
            ragPromptAddendum = ragData.prompt_addendum || "";
            const chunkCount = ragData.chunks?.length || 0;
            console.log(`📚 RAG: ${chunkCount} chunks in ${ragMs}ms  urgency=${ragUrgency.level}/${ragUrgency.category}`);
          } else {
            console.warn(`⚠️ RAG server returned ${ragResponse.status}; continuing without context`);
          }
        } catch (ragErr) {
          console.warn("⚠️ RAG server unreachable; continuing without context:", ragErr.message);
        }
      } else {
        console.log('⏭️ RAG skipped (useRAG=false) — Groq only');
        metrics.ragTime = '0.00';
      }

      console.log('Calling Groq API...');
      console.log('URL:', GROQ_API_URL);

      const oylanStartTime = performance.now();

      // The QUESTION's language wins over the UI toggle. If a Kazakh UI
      // user types a Russian question, they still get a Russian answer.
      const questionLang = detectQuestionLang(message) || userLanguage;
      const hintedContent = `${message}`.trim();

      const baseInstruction =
        questionLang === 'kk'
          ? `Сен ҚР заңнамасы бойынша заңгер-ассистентсің. Қазақша ғана жауап бер. Нақты заңға, кодекске немесе бапқа сілтеме жасап жауап бер (мысалы: "Еңбек кодексінің 53-бабына сәйкес..."). Қысқа әрі нақты жауап бер (2–4 сөйлем). <think> қолданба.`
        : questionLang === 'ru'
          ? `Ты юридический ассистент по законодательству РК. Отвечай только на русском. Всегда ссылайся на конкретный закон, кодекс и номер статьи (например: "Согласно статье 53 Трудового кодекса РК..."). Дай краткий и чёткий ответ (2–4 предложения). Не используй <think>.`
          : `You are a legal assistant for Kazakhstan law. Answer only in English. Always cite the specific law, code and article number (e.g. "Under Article 53 of the Labour Code of the RK..."). Give a concise, clear answer (2–4 sentences). Do not use <think>.`;

      const buildGroundedPrompt = (ctx, lang) => {
        if (lang === 'kk') {
          return `Сен Қазақстан Республикасының заңнамасы бойынша сұрақтарға жауап беретін заңгер-ассистентсің.

ТІЛ ЕРЕЖЕСІ (МАҢЫЗДЫ): Пайдаланушының сұрағы ҚАЗАҚ тілінде. Жауабыңды ТЕК ҚАЗАҚ тілінде бер. Контекстегі баптар орыс тілінде болса да, жауабыңды қазақ тіліне аудар. Орыс тілінде бір ауыз сөз де жазба.

Толық әрі нақты жауап бер. 2–4 сөйлеммен түсіндір: (а) қандай заңның қай бабы негіз болғанын атап көрсет, (ә) баптың мәнін қысқаша түсіндір. <think> қолданба.

Контекст (заңның нақты баптары — сенің ЖАЛҒЫЗ ақпарат көзің):
${ctx}

ЕРЕЖЕЛЕР (қатаң орында):
1. Тек жоғарыдағы Контексті пайдалан.
2. Жауабыңды әрдайым нақты заң мен баптың нөмірінен баста (мысалы: "Мемлекеттік сатып алу туралы Заңның 13-бабына сәйкес...").
3. Егер Контексте бір нәрсе анық жазылса, оны тастап кетпе — оқырманға түсіндір.
4. Егер жауап Контексте болмаса, тек былай жауап бер: "Берілген заң мәтіндерінде бұл сұраққа жауап жоқ."
5. Өз біліміңді ҚОЛДАНБА. Ешқандай факт ойлап ТАППА.`;
        }
        if (lang === 'ru') {
          return `Ты юридический ассистент по законодательству Республики Казахстан.

ПРАВИЛО ЯЗЫКА (ВАЖНО): Вопрос пользователя на РУССКОМ языке. Отвечай ТОЛЬКО на РУССКОМ языке. Даже если найденные статьи закона написаны на казахском, ты обязан переформулировать ответ на русском. Ни одного слова на казахском в ответе.

Дай развёрнутый и содержательный ответ. 2–4 предложения: (а) назови конкретный закон и номер статьи, (б) кратко объясни суть. Не используй <think>.

Контекст (конкретные статьи закона — это твой ЕДИНСТВЕННЫЙ источник):
${ctx}

ПРАВИЛА (строго):
1. Отвечай ТОЛЬКО на основе Контекста выше.
2. Всегда начинай ответ с точной ссылки на закон и номер статьи (например: "Согласно статье 13 Закона о государственных закупках...").
3. Если в Контексте есть детали — не опускай их, объясни читателю.
4. Если ответа в Контексте нет — ответь ТОЧНО: "В предоставленных статьях закона нет ответа на этот вопрос."
5. НЕ используй общие знания. НЕ выдумывай нормы права.`;
        }
        return `You are a legal assistant for the laws of the Republic of Kazakhstan.

LANGUAGE RULE (IMPORTANT): The user's question is in ENGLISH. Answer ONLY in English. Even if the retrieved law articles are in Russian or Kazakh, rephrase the answer in English.

Give a detailed, substantive answer. 2–4 sentences: (a) name the specific law and article number, (b) briefly explain the substance. Do not use <think>.

Context (specific law articles — this is your ONLY source of truth):
${ctx}

RULES (strict):
1. Use ONLY the Context above.
2. Always begin the answer with an exact citation to the law and article (e.g. "Under Article 13 of the Public Procurement Law…").
3. If details are present in the Context, do not skip them — explain them to the reader.
4. If the answer is not in the Context, reply EXACTLY: "The provided law articles do not answer this question."
5. Do NOT use general knowledge. Do NOT invent legal norms.`;
      };

      let systemPrompt = ragContext
        ? buildGroundedPrompt(ragContext, questionLang)
        : baseInstruction;
      // Urgency layering: urgent prepends the advocate template so it
      // dominates the framing; sensitive appends a follow-up invitation.
      if (ragUrgency.level === 'urgent' && ragPromptAddendum) {
        systemPrompt = ragPromptAddendum + '\n\n---\n\n' + systemPrompt;
      } else if (ragUrgency.level === 'sensitive' && ragPromptAddendum) {
        systemPrompt = systemPrompt + ragPromptAddendum;
      }

      console.log('Sending to Groq with model:', GROQ_MODEL);

      const response = await fetch(GROQ_API_URL, {
        method: "POST",
        headers: {
          "Authorization": `Bearer ${GROQ_API_KEY}`,
          "Content-Type": "application/json"
        },
        body: JSON.stringify({
          model: GROQ_MODEL,
          messages: [
            { role: "system", content: systemPrompt },
            { role: "user",   content: hintedContent }
          ],
          max_tokens: 400,
          temperature: 0.1
        })
      });

      const oylanEndTime = performance.now();
      metrics.oylanTime = ((oylanEndTime - oylanStartTime) / 1000).toFixed(2);

      console.log('Groq API response status:', response.status);
      console.log('Groq API time:', metrics.oylanTime, 's');

      if (!response.ok) {
        const errorText = await response.text();
        console.error('Groq API error response:', errorText);
        throw new Error(`Groq API error! status: ${response.status}, details: ${errorText}`);
      }

      const data = await response.json();
      console.log('Groq API response:', data);

      let responseText = data.choices?.[0]?.message?.content || "No response";
      const rawResponseText = responseText;

      console.log('Raw response text:', responseText);
      console.log('Raw response length:', responseText.length);

      console.log('🧹 Starting to clean thinking tags...');

      if (responseText.includes('</think>')) {
        const parts = responseText.split('</think>');
        responseText = parts[parts.length - 1].trim();
        console.log('✂️ Kept content after </think>');
      } else if (responseText.includes('<think>')) {
        responseText = responseText.split('<think>').pop().trim();
        console.log('✂️ Stripped orphaned <think> tag, kept following content');
      }

      responseText = responseText.replace(/<\/?think[^>]*>/gi, '');
      responseText = responseText.replace(/\[?\/?думаю\]?/gi, '');

      responseText = responseText.replace(/^(Okay|Alright|Let me|I need to|First|So|Well|The user wrote|It translates to|I should),?\s+[\s\S]*?(\n\n[А-ЯӘҒҚҢӨҰҮҺІа-яәғқңөұүһі]|\n\n[A-Z][a-z]|$)/gi, '$2');
      responseText = responseText.replace(/^.*?(Let me think|I should|I need to|The user|It translates).*?\n/gim, '');
      responseText = responseText.replace(/^.*?which is in (Kazakh|Russian|English).*?\n/gim, '');

      responseText = responseText.replace(/^(Thinking:|Analysis:|Plan:|Step \d+:).*$/gim, '');

      responseText = responseText.replace(/^(continuation|answer|response|reply|result)\.?\s*/i, '');
      responseText = responseText.replace(/^(Continuation|Answer|Response|Reply|Result):\s*/gim, '');

      responseText = responseText.replace(/^(қазақша|english|русский|kazakh|russian)\s*\n*/gi, '');

      responseText = responseText.replace(/\n\s*\n\s*\n+/g, '\n\n');
      responseText = responseText.replace(/^\s+|\s+$/g, '');
      responseText = responseText.trim();

      responseText = responseText.replace(/^[^A-Za-zА-Яа-яӘәҒғҚқҢңӨөҰұҮүҺһІі]+/u, '');

      const sentences = responseText.split(/(?<=[.!?])\s+/).filter(Boolean);
      console.log('📝 Total sentences found:', sentences.length);
      console.log('📝 Sentences:', sentences);

      if (userLanguage === 'kk' || userLanguage === 'ru') {
        const cyrillicSentences = sentences.filter(s => {
          const cyrillicLetters = (s.match(/[А-Яа-яӘәҒғҚқҢңӨөҰұҮүҺһІі]/g) || []).length;
          const latinLetters = (s.match(/[A-Za-z]/g) || []).length;
          const endsWithPunctuation = /[.!?]$/.test(s.trim());
          console.log(`  - Sentence: "${s.substring(0, 50)}..." | Cyrillic: ${cyrillicLetters}, Latin: ${latinLetters}, Complete: ${endsWithPunctuation}`);
          return cyrillicLetters > latinLetters && endsWithPunctuation;
        });

        console.log('✅ Cyrillic sentences after filter:', cyrillicSentences.length);
        const hasCyrillicSentences = cyrillicSentences.length > 0;

        if (cyrillicSentences.length > 0) {
          const maxSentences = 12;
          const completeSentences = cyrillicSentences.slice(0, maxSentences);
          responseText = completeSentences.join(' ').trim();
          if (cyrillicSentences.length > maxSentences) {
            responseText += '...';
            console.log(`✂️ Truncated to ${maxSentences} sentences (had ${cyrillicSentences.length})`);
          }
          console.log('✂️ Using Cyrillic sentences only to avoid English reasoning');
        } else if (sentences.length > 0) {
          const longest = sentences.reduce((a, b) => (b.length > a.length ? b : a), sentences[0]);
          responseText = longest.trim();
          console.warn('⚠️ No Cyrillic sentences found, using longest available sentence instead of greeting fallback');
        } else {
          console.warn('⚠️ No valid sentences found, using greeting fallback');
          responseText = userLanguage === 'kk'
            ? 'Кешіріңіз, мен сұрағыңызды түсінбедім. Басқаша қойып көріңіз.'
            : userLanguage === 'ru'
            ? 'Извините, я не понял ваш вопрос. Попробуйте переформулировать.'
            : 'Sorry, I did not understand your question. Please try rephrasing.';
        }
      }

      console.log('Cleaned response text:', responseText);
      console.log('Cleaned response length:', responseText.length);

      let detectedLang = detectLanguage(responseText) || userLanguage;
      console.log('Detected language:', detectedLang);
      console.log('Expected language:', userLanguage);

      const thinkingIndicators = /\b(then|first|next|after|but wait|maybe|should i|perhaps|also|finally|wait|oh)\b.*\b(the|a|an|to|for|with|from)\b/i;
      const isStillThinking = detectedLang === 'en' && userLanguage !== 'en' && thinkingIndicators.test(responseText) && (!sentences || sentences.length === 0);

      const hasOrphanThink = rawResponseText.includes('<think>') && !rawResponseText.includes('</think>');
      const hasCyrillicAfterClean = /[А-Яа-яӘәҒғҚқҢңӨөҰұҮүҺһІі]/.test(responseText);
      const looksTruncated = !hasCyrillicAfterClean && (responseText.trim().startsWith('*') || responseText.trim().length < 15);

      if (!responseText || responseText.length < 5 || isStillThinking || looksTruncated) {
        if (isStillThinking) {
          console.warn('⚠️ Response is still thinking content in English! Using fallback.');
        } else if (looksTruncated) {
          console.warn('⚠️ Response too short or truncated after cleaning, using fallback');
        } else {
          console.warn('Response too short after cleaning, using fallback');
        }

        const friendlyFallback = userLanguage === 'kk'
          ? 'Сәлем! Сізге қалай көмектесе аламын?'
          : userLanguage === 'ru'
          ? 'Привет! Чем могу помочь?'
          : 'Hi! How can I help you?';
        const errorFallback = userLanguage === 'kk'
          ? 'Кешіріңіз, жауап беру мүмкін болмады. Сұрағыңызды қайталап көріңіз.'
          : userLanguage === 'ru'
          ? 'Извините, не смог ответить. Попробуйте переформулировать вопрос.'
          : 'Sorry, could not respond. Please try rephrasing your question.';

        const mentionsRoot = /(түбір|root|sqrt)/i.test(message || '');
        const numMatch = (message || '').match(/-?\d+(\.\d+)?/);
        let mathFallback = null;
        if (isStillThinking && mentionsRoot && numMatch) {
          const num = parseFloat(numMatch[0]);
          const root = Math.sqrt(Math.abs(num));
          mathFallback = userLanguage === 'kk'
            ? `${num} санының түбірі ${root}.`
            : userLanguage === 'ru'
            ? `Квадратный корень из ${num} равен ${root}.`
            : `The square root of ${num} is ${root}.`;
        }

        responseText = mathFallback || (hasOrphanThink ? friendlyFallback : errorFallback);
        detectedLang = userLanguage;
      }

      // Detailed legal answers need room. Urgent gets a bit more headroom
      // for the 3-paragraph advocate template.
      const maxWords = ragUrgency.level === 'urgent' ? 180 : 120;
      const words = responseText.split(/\s+/).filter(word => word.length > 0);

      console.log(`=== WORD COUNT CHECK ===`);
      console.log(`Total words before truncation: ${words.length}`);
      console.log(`Max words allowed: ${maxWords}`);

      if (words.length > maxWords) {
        console.log(`⚠️ Response too long! Truncating from ${words.length} to ${maxWords} words`);

        const truncatedWords = words.slice(0, maxWords);
        let truncatedText = truncatedWords.join(' ');

        const lastPeriod = truncatedText.lastIndexOf('.');
        const lastExclamation = truncatedText.lastIndexOf('!');
        const lastQuestion = truncatedText.lastIndexOf('?');
        const lastSentenceEnd = Math.max(lastPeriod, lastExclamation, lastQuestion);

        if (lastSentenceEnd > 0 && lastSentenceEnd > truncatedText.length * 0.5) {
          responseText = truncatedText.substring(0, lastSentenceEnd + 1);
          console.log(`✂️ Truncated at sentence boundary (position ${lastSentenceEnd})`);
        } else {
          responseText = truncatedText;
          if (!responseText.match(/[.!?]$/)) {
            responseText += '...';
          }
          console.log(`✂️ No sentence boundary found, added ellipsis`);
        }

        console.log(`✂️ Truncated response:`, responseText.substring(0, 100) + '...');
      } else {
        console.log(`✅ Response length OK (${words.length} words)`);
      }

      console.log(`Final response word count: ${responseText.split(/\s+/).filter(w => w.length > 0).length}`);

      console.log('=== TTS ===');
      const ttsStartTime = performance.now();
      console.log('TTS Language:', detectedLang, '· Voice Gender:', voiceGender);

      const audioBlob = await requestTTSForLang(responseText, detectedLang, voiceGender, selectedAvatar);

      const ttsEndTime = performance.now();
      metrics.mangiSozTime = ((ttsEndTime - ttsStartTime) / 1000).toFixed(2);
      console.log('TTS Time:', metrics.mangiSozTime, 's');

      const audioUrl = URL.createObjectURL(audioBlob);

      const wordCount = responseText.split(/\s+/).length;
      const estimatedDuration = (wordCount / 150) * 60;
      metrics.audioDuration = estimatedDuration.toFixed(2);

      const lipsync = generateLipsync(responseText, estimatedDuration);

      const aiMessage = {
        role: 'assistant',
        text: responseText,
        timestamp: new Date().toISOString()
      };
      setChatHistory(prev => [...prev, aiMessage]);

      const endTime = performance.now();
      metrics.totalTime = ((endTime - startTime) / 1000).toFixed(2);

      console.log('=== PERFORMANCE METRICS ===');
      console.log('Total Time:', metrics.totalTime, 's');
      console.log('STT Time:', metrics.sttTime, 's');
      console.log('Oylan LLM Time:', metrics.oylanTime, 's');
      console.log('TTS Time:', metrics.mangiSozTime, 's');
      console.log('Audio Duration:', metrics.audioDuration, 's');

      setPerformanceMetrics(metrics);

      setMessages((messages) => [...messages, {
        id: Date.now() + Math.random(),
        text: responseText,
        audioUrl,
        useTTS: true,
        animation: "Talking_1",
        facialExpression: "smile",
        lipsync,
        estimatedDuration,
      }]);
      setLoading(false);

    } catch (err) {
      console.error('Chat error:', err);
      console.error('Error type:', err.name);
      console.error('Error stack:', err.stack);
      setError(err.message);

      const fallbackResponse = {
        id: Date.now() + Math.random(),
        text: userLanguage === 'kk'
          ? 'Кешіріңіз, қазір жауап бере алмаймын. Байланысты тексеріңіз.'
          : userLanguage === 'ru'
          ? 'Извините, сейчас не могу ответить. Проверьте соединение.'
          : "Sorry, I can't respond right now. Please check the connection.",
        audio: null,
        useTTS: false,
        animation: "Idle",
        facialExpression: "sad",
        lipsync: null
      };

      console.log('Setting fallback response:', fallbackResponse);
      setMessages((messages) => [...messages, fallbackResponse]);
    } finally {
      setLoading(false);
    }
  };

  const onMessagePlayed = () => {
    setMessages((messages) => messages.slice(1));
  };

  const stopSpeaking = () => {
    setMessages([]);
  };

  const showGreeting = async (greetingText, greetingLanguage = language) => {
    if (loading || message) {
      console.log('Already busy, skipping greeting');
      return;
    }

    console.log('Showing greeting:', greetingText, 'in language:', greetingLanguage);

    try {
      const audioBlob = await requestTTSForLang(greetingText, greetingLanguage, voiceGender, selectedAvatar);
      const audioUrl = URL.createObjectURL(audioBlob);

      const wordCount = greetingText.split(/\s+/).length;
      const estimatedDuration = (wordCount / 150) * 60;

      const lipsync = generateLipsync(greetingText, estimatedDuration);

      const greetingMessage = {
        id: Date.now() + Math.random(),
        text: greetingText,
        audioUrl: audioUrl,
        lipsync: lipsync,
        animation: "Talking_1",
        facialExpression: "smile",
        estimatedDuration: estimatedDuration
      };

      console.log('Showing greeting message');
      setMessages((messages) => [...messages, greetingMessage]);

    } catch (err) {
      console.error('Failed to show greeting:', err);
    }
  };

  useEffect(() => {
    if (messages.length > 0) {
      setMessage(messages[0]);
    } else {
      setMessage(null);
    }
  }, [messages]);

  return (
    <ChatContext.Provider
      value={{
        chat,
        message,
        onMessagePlayed,
        stopSpeaking,
        showGreeting,
        loading,
        cameraZoomed,
        setCameraZoomed,
        language,
        setLanguage,
        voiceGender,
        setVoiceGender,
        performanceMetrics,
        setSttTime,
        chatHistory,
        selectedAvatar,
        setSelectedAvatar,
        useRAG,
        setUseRAG,
      }}
    >
      {children}
    </ChatContext.Provider>
  );
};

export const useChat = () => {
  const context = useContext(ChatContext);
  if (!context) {
    throw new Error("useChat must be used within a ChatProvider");
  }
  return context;
};
