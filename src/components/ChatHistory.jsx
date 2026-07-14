import { useEffect, useRef } from 'react';

export const ChatHistory = ({ messages, userLanguage }) => {
    const messagesEndRef = useRef(null);

    const translations = {
        kk: { title: 'Кеңес тарихы', you: 'Сіз', assistant: 'Кеңесші', empty: 'Құқығыңыз туралы сұрақ қойыңыз — жауап нақты бапқа сілтенеді.' },
        ru: { title: 'История консультации', you: 'Вы', assistant: 'Консультант', empty: 'Задайте вопрос о своих правах — ответ сошлётся на конкретную статью.' },
        en: { title: 'Consultation history', you: 'You', assistant: 'Advisor', empty: 'Ask about your rights — every answer cites a specific article.' },
    };

    const t = translations[userLanguage] || translations.en;

    useEffect(() => {
        messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    }, [messages]);

    return (
        <div className="w-96 h-full flex flex-col border-r-2"
            style={{
                background: 'var(--ui-panel-bg)',
                color: 'var(--ui-panel-fg)',
                borderColor: 'var(--ui-panel-border)',
            }}>
            {/* Header */}
            <div className="ui-topbar p-3 flex-shrink-0 relative z-10"
                style={{ boxShadow: '0 4px 10px -6px rgba(0,0,0,0.4)' }}>
                <h2 className="italic font-bold text-base flex items-center gap-2"
                    style={{ fontFamily: 'var(--ui-font-display)' }}>
                    <svg className="w-4 h-4" style={{ color: 'var(--ui-accent)' }} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
                            d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" />
                    </svg>
                    {t.title}
                </h2>
            </div>

            {/* Messages */}
            <div className="flex-1 overflow-y-auto p-4 space-y-3 min-h-0 scrollbar-thin">
                {messages.length === 0 ? (
                    <div className="flex flex-col items-center justify-center h-full text-center">
                        <div className="text-6xl mb-2 opacity-30">💭</div>
                        <p className="italic text-sm opacity-70"
                            style={{ fontFamily: 'var(--ui-font-body)' }}>
                            {t.empty}
                        </p>
                    </div>
                ) : (
                    <>
                        {messages.map((msg, index) => (
                            <div
                                key={`${msg.timestamp}-${index}`}
                                className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'} animate-fade-up`}
                            >
                                <div
                                    className="max-w-[85%] px-4 py-2.5 shadow-md text-sm leading-relaxed"
                                    style={{
                                        borderRadius: 'var(--ui-radius)',
                                        background: msg.role === 'user'
                                            ? 'var(--ui-msg-name-bg)'
                                            : 'var(--ui-msg-bg)',
                                        color: msg.role === 'user'
                                            ? 'var(--ui-btn-fg)'
                                            : 'var(--ui-msg-fg)',
                                        fontFamily: msg.role === 'user'
                                            ? 'var(--ui-font-body)'
                                            : 'var(--ui-font-display)',
                                        fontStyle: msg.role === 'user' ? 'normal' : 'italic',
                                    }}
                                >
                                    {msg.text}
                                </div>
                            </div>
                        ))}
                        <div ref={messagesEndRef} />
                    </>
                )}
            </div>
        </div>
    );
};
