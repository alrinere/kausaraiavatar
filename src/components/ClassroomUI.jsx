import { useRef, useState, useEffect } from "react";
import { Link } from "react-router-dom";
import { useChat } from "../hooks/useChat";
import { VoiceRecognition } from "./VoiceRecognition";
import { PerformanceMetrics } from "./PerformanceMetrics";
import { ChatHistory } from "./ChatHistory";

const themeClassFor = (env) => {
    switch (env) {
        case 'office':      return 'theme-office';
        case 'living_room': return 'theme-living-room';
        case 'classroom':
        default:            return 'theme-classroom';
    }
};

export const ClassroomUI = ({ hidden, userInfo, ...props }) => {
    const input = useRef();
    const { chat, loading, cameraZoomed, setCameraZoomed, message, setLanguage, voiceGender, setVoiceGender, stopSpeaking, chatHistory } = useChat();

    const [isVoiceActive, setIsVoiceActive] = useState(false);
    const [showSettings, setShowSettings] = useState(false);
    const voiceRecognitionRef = useRef();
    const [lastInteractionTime, setLastInteractionTime] = useState(Date.now());

    const userLanguage    = userInfo?.language || 'kk';
    const selectedAvatar  = userInfo?.avatar || 'avatar1';
    const environment     = userInfo?.environment || 'classroom';
    const themeClass      = themeClassFor(environment);

    useEffect(() => {
        setLanguage(userLanguage);
        if (userInfo?.voiceGender) setVoiceGender(userInfo.voiceGender);
    }, [userLanguage, userInfo?.voiceGender, setLanguage, setVoiceGender]);

    const sendMessage = (text = null, voiceSttTime = null) => {
        const messageText = text || input.current.value;
        if (!loading && !message && messageText.trim()) {
            chat(messageText.trim(), userLanguage, voiceSttTime);
            setLastInteractionTime(Date.now());
        }
    };

    const handleVoiceTranscript = (transcript) => {
        if (transcript.trim() && input.current) {
            input.current.value = transcript;
            input.current.focus();
        }
    };

    const handleAutoSend = (transcript, sttTime) => {
        if (transcript.trim()) {
            const sttTimeValue = parseFloat(sttTime) || 0;
            if (input.current) input.current.value = transcript;
            setTimeout(() => sendMessage(transcript, sttTimeValue), 500);
        }
    };

    const handleVoiceToggle = (isActive) => {
        setIsVoiceActive(isActive);
        if (isActive) setLastInteractionTime(Date.now());
    };

    const handleStopSpeaking = () => {
        stopSpeaking();
        voiceRecognitionRef.current?.forceStop();
        if (input.current) input.current.value = "";
        setIsVoiceActive(false);
    };

    useEffect(() => {
        if (voiceRecognitionRef.current) {
            if (loading || message) {
                voiceRecognitionRef.current.pauseListening();
            } else if (input.current) {
                input.current.value = "";
            }
        }
    }, [loading, message]);

    if (hidden) return null;

    // Advisor display names keyed by the model path chosen on the landing
    // page. Falls back to legacy keys, then Connor.
    const advisorNames = {
        '/models/avatar.glb': 'Connor',
        '/models/aspandiyar.glb': 'Gavin',
        '/models/batyr.glb': 'Kara',
        avatar1: 'Connor', avatar2: 'Gavin', avatar3: 'Kara',
    };
    const advisorName = advisorNames[selectedAvatar] || 'Connor';

    const translations = {
        kk: { talkingWith: advisorName, connectedTo: 'ҚР заңдарына негізделген', placeholder: ' ', send: 'Жіберу', thinking: 'Заңнан іздеп жатыр...', stop: 'Тоқтату' },
        ru: { talkingWith: advisorName, connectedTo: 'На основе законов РК', placeholder: ' ', send: 'Отправить', thinking: 'Ищу в законах...', stop: 'Остановить' },
        en: { talkingWith: advisorName, connectedTo: 'Grounded in RK law', placeholder: ' ', send: 'Send', thinking: 'Searching the law...', stop: 'Stop' },
    };
    const t = translations[userLanguage] || translations.en;

    // Optional themed decoration overlay on the 3D scene
    const sceneOverlay = () => {
        if (environment === 'office') {
            return <div className="pointer-events-none absolute inset-0
                bg-[radial-gradient(ellipse_at_center,transparent_35%,rgba(0,0,0,0.75)_100%)]" />;
        }
        return null;
    };

    return (
        <div className={`${themeClass} fixed inset-0 z-10 flex flex-col`}
            style={{ color: 'var(--ui-topbar-fg)', fontFamily: 'var(--ui-font-body)' }}>

            {/* Top bar */}
            <div className="ui-topbar ui-glass p-4 relative z-20"
                style={{ boxShadow: '0 8px 24px -8px rgba(0,0,0,0.35)' }}>
                <div className="max-w-7xl mx-auto flex justify-between items-center">
                    <div className="flex items-center gap-4">
                        <Link to="/" className="flex items-center gap-3 group">
                            <div className="w-9 h-9 rounded-lg grid place-items-center
                                bg-[color:var(--ui-accent)] text-[color:var(--ui-btn-fg)]
                                shadow-md group-hover:rotate-[8deg] transition-transform">
                                <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor"
                                    strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
                                    <path d="M12 3v18M7 21h10M5 7h14M12 5.2 5 7l-2.4 5.2a3 3 0 0 0 4.8 0L5 7m14 0-2.4 5.2a3 3 0 0 0 4.8 0L19 7 12 5.2" />
                                </svg>
                            </div>
                            <span className="font-bold text-lg"
                                style={{ fontFamily: 'var(--ui-font-display)' }}>
                                ISSAI Avatar
                            </span>
                        </Link>
                        <span className="text-sm opacity-80 pl-3 border-l"
                            style={{ borderColor: 'var(--ui-panel-border)' }}>
                            {t.talkingWith}
                        </span>
                    </div>

                    <div className="flex items-center gap-4">
                        <div className="flex items-center gap-2 text-xs uppercase tracking-widest opacity-85"
                            style={{ fontFamily: 'var(--ui-font-mono)' }}>
                            <span className="w-2 h-2 rounded-full animate-pulse"
                                style={{ background: 'var(--ui-accent)', boxShadow: '0 0 8px currentColor' }} />
                            {t.connectedTo}
                        </div>
                        <button
                            onClick={() => setShowSettings(!showSettings)}
                            className="ui-btn p-2"
                            title="Settings"
                        >
                            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
                                    d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z" />
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
                            </svg>
                        </button>
                    </div>
                </div>
            </div>

            {/* Settings */}
            {showSettings && (
                <div className="absolute top-20 right-4 z-50 ui-panel ui-glass p-5 min-w-64 animate-fade-up">
                    <h3 className="font-bold text-lg mb-3" style={{ fontFamily: 'var(--ui-font-display)' }}>Settings</h3>
                    <div className="space-y-4">
                        <div>
                            <label className="text-[10px] tracking-widest uppercase opacity-70 block mb-1"
                                style={{ fontFamily: 'var(--ui-font-mono)' }}>
                                Voice Gender
                            </label>
                            <button
                                onClick={() => setVoiceGender(voiceGender === 'female' ? 'male' : 'female')}
                                className="ui-btn w-full px-3 py-2 text-sm"
                            >
                                {voiceGender === 'female' ? '♀ Female' : '♂ Male'}
                            </button>
                        </div>
                        <div>
                            <label className="text-[10px] tracking-widest uppercase opacity-70 block mb-1"
                                style={{ fontFamily: 'var(--ui-font-mono)' }}>
                                Camera View
                            </label>
                            <button
                                onClick={() => setCameraZoomed(!cameraZoomed)}
                                className="ui-btn w-full px-3 py-2 text-sm"
                            >
                                {cameraZoomed ? '🔍 Zoom Out' : '🔎 Zoom In'}
                            </button>
                        </div>
                    </div>
                </div>
            )}

            {/* Main viewport */}
            <div className="flex-1 flex relative overflow-hidden">
                <ChatHistory messages={chatHistory} userLanguage={userLanguage} />

                <div className="flex-1 relative" style={{ background: 'var(--ui-bg-scene)' }}>
                    {props.children}
                    {sceneOverlay()}

                    {message && message.text && (
                        <>
                            {/* Floating stop button — always reachable, even
                                when the speech-card text is long enough to
                                need internal scrolling. */}
                            <button
                                onClick={handleStopSpeaking}
                                className="ui-btn absolute top-4 right-4 z-30 px-4 py-2 text-xs shadow-lg flex items-center gap-1.5 animate-fade-up"
                                title={t.stop}
                            >
                                <svg className="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round"><path d="M6 6l12 12M18 6L6 18"/></svg>
                                {t.stop}
                            </button>

                            <div className="absolute bottom-24 left-1/2 -translate-x-1/2 max-w-2xl w-[92%] animate-fade-up">
                                <div className="ui-msg-card">
                                    <div className="ui-msg-name">
                                        {advisorName}
                                    </div>
                                    <div className="flex items-start gap-4 pt-2">
                                        <div className="w-11 h-11 rounded-full grid place-items-center shrink-0 border"
                                            style={{
                                                background: 'var(--ui-msg-name-bg)',
                                                borderColor: 'rgba(255,255,255,0.6)',
                                                color: '#ffffff',
                                            }}>
                                            <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor"
                                                strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
                                                <path d="M12 3v18M7 21h10M5 7h14M12 5.2 5 7l-2.4 5.2a3 3 0 0 0 4.8 0L5 7m14 0-2.4 5.2a3 3 0 0 0 4.8 0L19 7 12 5.2" />
                                            </svg>
                                        </div>
                                        {/* Cap the card body height so long
                                            answers scroll internally instead
                                            of pushing controls off-screen. */}
                                        <div className="flex-1 overflow-y-auto scrollbar-thin pr-1"
                                            style={{ maxHeight: '40vh' }}>
                                            <p className="ui-msg-text text-lg">
                                                {message.text}
                                                <span className="cursor-blink ml-1"
                                                    style={{ color: 'var(--ui-accent)' }}>▍</span>
                                            </p>
                                        </div>
                                    </div>
                                </div>
                            </div>
                        </>
                    )}
                </div>

                <aside className="w-80 p-4 overflow-y-auto scrollbar-thin border-l-2"
                    style={{
                        background: 'var(--ui-panel-bg)',
                        color: 'var(--ui-panel-fg)',
                        borderColor: 'var(--ui-panel-border)',
                    }}>
                    <div className="mb-3">
                        <h3 className="font-bold text-lg"
                            style={{ fontFamily: 'var(--ui-font-display)' }}>
                            Response timing
                        </h3>
                        <div className="h-0.5 mt-1 opacity-40"
                            style={{ background: 'var(--ui-accent)' }} />
                    </div>
                    <PerformanceMetrics />
                </aside>
            </div>

            {/* Bottom input bar */}
            <div className="ui-bottombar p-5 relative z-20"
                style={{ boxShadow: '0 -8px 24px -8px rgba(0,0,0,0.35)' }}>
                <div className="max-w-4xl mx-auto">
                    <div className="flex items-center gap-4">
                        <VoiceRecognition
                            ref={voiceRecognitionRef}
                            onTranscript={handleVoiceTranscript}
                            onAutoSend={handleAutoSend}
                            onToggle={handleVoiceToggle}
                            language={userLanguage}
                        />

                        <div className="relative flex-1">
                            <input
                                className="ui-input w-full px-6 py-4 text-lg"
                                placeholder={isVoiceActive ? `🎤 ${t.placeholder}` : t.placeholder}
                                ref={input}
                                onKeyDown={(e) => { if (e.key === "Enter") sendMessage(); }}
                            />
                            {isVoiceActive && (
                                <div className="absolute right-4 top-1/2 -translate-y-1/2 flex gap-1">
                                    <span className="w-1 h-3 rounded-full animate-pulse"
                                        style={{ background: 'var(--ui-accent)' }} />
                                    <span className="w-1 h-5 rounded-full animate-pulse"
                                        style={{ background: 'var(--ui-accent)', animationDelay: '0.1s' }} />
                                    <span className="w-1 h-3 rounded-full animate-pulse"
                                        style={{ background: 'var(--ui-accent)', animationDelay: '0.2s' }} />
                                </div>
                            )}
                        </div>

                        <button
                            disabled={loading || message}
                            onClick={() => sendMessage()}
                            className="ui-btn px-7 py-3.5 text-lg"
                        >
                            {loading ? (
                                <span className="flex items-center gap-2">
                                    <span className="w-5 h-5 border-2 border-current border-t-transparent rounded-full animate-spin" />
                                    {t.thinking}
                                </span>
                            ) : (
                                <span className="flex items-center gap-2">
                                    {t.send}
                                    <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M14 5l7 7m0 0l-7 7m7-7H3" />
                                    </svg>
                                </span>
                            )}
                        </button>
                    </div>

                    <div className="mt-3 text-center text-[10px] tracking-widest uppercase opacity-80"
                        style={{ fontFamily: 'var(--ui-font-mono)' }}>
                        Grounded in Kazakhstan law · Oylan LLM · Voice: {voiceGender === 'female' ? 'Female' : 'Male'} · Language: {userLanguage.toUpperCase()}
                    </div>
                </div>
            </div>
        </div>
    );
};
