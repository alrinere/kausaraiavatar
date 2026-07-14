import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useSound } from '../hooks/useSound';

export const LandingPage = () => {
    const navigate = useNavigate();
    const [isVisible, setIsVisible] = useState(false);
    const [selectedLanguage, setSelectedLanguage] = useState('kk');
    const [selectedAvatar, setSelectedAvatar] = useState('/models/avatar.glb');
    const [selectedVoice, setSelectedVoice] = useState('female');
    const [selectedEnvironment, setSelectedEnvironment] = useState('classroom');

    const playClick = useSound('/sounds/click.mp3', { volume: 0.35 });
    const playStart = useSound('/sounds/start.mp3', { volume: 0.5 });

    useEffect(() => { setIsVisible(true); }, []);

    // Paint the light legal scene edge-to-edge (the base body keeps a soft
    // sky wash; here we let the page grow with its content on scroll).
    useEffect(() => {
        const rootEl = document.getElementById('root');
        const prevRoot = { height: rootEl?.style.height, minHeight: rootEl?.style.minHeight };
        if (rootEl) {
            rootEl.style.height = 'auto';
            rootEl.style.minHeight = '100vh';
        }
        return () => {
            if (rootEl) {
                rootEl.style.height = prevRoot.height || '';
                rootEl.style.minHeight = prevRoot.minHeight || '';
            }
        };
    }, []);

    // Three legal advisors, each grounded in a branch of Republic of
    // Kazakhstan law. Detail unfolds on hover / selection.
    const advisors = [
        {
            id: '/models/avatar.glb',
            name: 'Connor',
            role: 'Labour & employment',
            icon: '/icons/male.png',
            bio: 'Unpaid wages, dismissal, contracts and leave — grounded in the Labour Code with the exact article.',
            tags: ['Labour Code', 'Employee rights', 'KK · RU'],
        },
        {
            id: '/models/aspandiyar.glb',
            name: 'Gavin',
            role: 'Tax & business',
            icon: '/icons/male.png',
            bio: 'Registering an ИП or ТОО, taxes, and eGov services — clear steps and required documents.',
            tags: ['Tax Code', 'Business', 'eGov'],
        },
        {
            id: '/models/batyr.glb',
            name: 'Kara',
            role: 'Criminal & protection',
            icon: '/icons/female.png',
            bio: 'Detention, your rights, and urgent situations — steady, direct answers when it matters most.',
            tags: ['Criminal Code', 'Your rights', 'Urgent'],
        },
    ];

    const languages = [
        { code: 'kk', name: 'Қазақша', icon: '/icons/lang-kk.png' },
        { code: 'ru', name: 'Русский', icon: '/icons/lang-ru.png' },
        { code: 'en', name: 'English', icon: '/icons/lang-en.png' },
    ];

    const environments = [
        { id: 'classroom',   name: 'Room', icon: '/icons/env-living-room.png' },
        { id: 'office',      name: 'Room', icon: '/icons/env-office.png' },
        { id: 'living_room', name: 'Room', icon: '/icons/env-classroom.png' },
    ];

    // Legal branches the assistant is grounded in.
    const coverage = ['Labour', 'Tax', 'Civil', 'Digital'];

    const handleStartLearning = () => {
        playStart();
        navigate('/classroom', {
            state: {
                language: selectedLanguage,
                avatar: selectedAvatar,
                voiceGender: selectedVoice,
                environment: selectedEnvironment,
            },
        });
    };

    const hideOnError = (e) => { e.currentTarget.style.visibility = 'hidden'; };

    const Scales = ({ className, stroke = 'currentColor' }) => (
        <svg className={className} viewBox="0 0 24 24" fill="none" stroke={stroke}
            strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
            <path d="M12 3v18M7 21h10M5 7h14M12 5.2 5 7l-2.4 5.2a3 3 0 0 0 4.8 0L5 7m14 0-2.4 5.2a3 3 0 0 0 4.8 0L19 7 12 5.2" />
        </svg>
    );

    return (
        <div className="relative min-h-screen w-full overflow-x-clip font-sf bg-scene-apple">

            {/* Floating navigation */}
            <header className="relative z-10 max-w-7xl mx-auto px-6 pt-6">
                <div className="glass-nav px-4 py-2.5 flex items-center justify-between">
                    <div className="flex items-center gap-3 pl-2">
                        <div className="w-9 h-9 rounded-full grid place-items-center overflow-hidden"
                            style={{ background: '#ffffff', border: '1px solid rgba(11,96,114,0.10)' }}>
                            <img src="/issai logo.png" alt="ISSAI" className="w-6 h-6 object-contain" />
                        </div>
                        <span className="font-sf-display text-[15px]" style={{ color: 'var(--ink)' }}>ISSAI Avatar</span>
                    </div>
                    <button onClick={() => navigate('/animation-test')} className="btn-ghost">
                        Test Animations
                    </button>
                </div>
            </header>

            <main className="relative z-10 max-w-6xl mx-auto px-6 pt-16 pb-20">

                {/* Hero */}
                <div className={`text-center mb-12 rise-in ${isVisible ? '' : 'opacity-0'}`}>
                    <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full mb-6"
                        style={{
                            background: 'rgba(255,255,255,0.7)',
                            border: '1px solid rgba(255,255,255,0.85)',
                            backdropFilter: 'blur(20px) saturate(170%)',
                            WebkitBackdropFilter: 'blur(20px) saturate(170%)',
                            boxShadow: 'inset 0 1px 0 rgba(255,255,255,0.9)',
                        }}>
                        <span className="w-1.5 h-1.5 rounded-full" style={{ background: 'var(--kz-gold)', boxShadow: '0 0 10px rgba(224,161,44,0.7)' }} />
                        <span className="text-[11px] uppercase tracking-[0.2em]" style={{ color: 'var(--ink)', fontWeight: 600 }}>AI Legal Companion · Grounded in RK law</span>
                    </div>

                    <h1 className="font-sf-hero text-[58px] sm:text-[80px] lg:text-[100px] leading-[0.95]" style={{ color: 'var(--ink)' }}>
                        Know your rights, <br className="hidden sm:block" />
                        <span
                            style={{
                                background: 'linear-gradient(95deg, var(--kz-sky-bright) 0%, var(--kz-sky-strong) 48%, var(--kz-gold) 100%)',
                                WebkitBackgroundClip: 'text',
                                WebkitTextFillColor: 'transparent',
                                backgroundClip: 'text',
                            }}
                        >
                            in plain words.
                        </span>
                    </h1>

                    <p className="mt-6 max-w-2xl mx-auto text-[17px] leading-relaxed font-sf" style={{ color: 'var(--ink-dim)' }}>
                        Ask a legal question out loud and get a grounded answer that cites the exact article of Kazakhstan law it comes from.
                    </p>

                    {/* Coverage chips */}
                    <div className="mt-8 flex flex-wrap items-center justify-center gap-2.5">
                        {coverage.map((c) => (
                            <span key={c} className="trust-chip">
                                <span className="trust-chip__dot" />
                                {c}
                            </span>
                        ))}
                    </div>
                </div>

                {/* Main panel */}
                <div className={`glass-surface p-8 sm:p-10 rise-in`} style={{ animationDelay: '140ms' }}>

                    {/* Advisors */}
                    <section className="mb-10">
                        <h2 className="section-title">Choose your advisor</h2>
                        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                            {advisors.map((advisor) => {
                                const active = selectedAvatar === advisor.id;
                                return (
                                    <button
                                        key={advisor.id}
                                        type="button"
                                        onClick={() => { playClick(); setSelectedAvatar(advisor.id); }}
                                        className={`avatar-card text-left ${active ? 'avatar-card--active' : ''}`}
                                    >
                                        <div className="avatar-card__portrait">
                                            <img src={advisor.icon} alt="" onError={hideOnError} />
                                        </div>

                                        <div>
                                            <h3 className="avatar-card__name">{advisor.name}</h3>
                                            <p className="avatar-card__role">{advisor.role}</p>
                                        </div>
                                    </button>
                                );
                            })}
                        </div>
                    </section>

                    {/* Language */}
                    <section className="mb-10">
                        <h2 className="section-title">Language</h2>
                        <div className="grid grid-cols-3 gap-3">
                            {languages.map((lang) => (
                                <button
                                    key={lang.code}
                                    onClick={() => { playClick(); setSelectedLanguage(lang.code); }}
                                    className={`glass-pill flex items-center gap-3 justify-center ${selectedLanguage === lang.code ? 'glass-pill--active' : ''}`}
                                >
                                    <img src={lang.icon} alt="" className="w-6 h-6 object-contain" onError={hideOnError} />
                                    <span className="text-[14px]">{lang.name}</span>
                                </button>
                            ))}
                        </div>
                    </section>

                    {/* Setting */}
                    <section className="mb-10">
                        <h2 className="section-title">Setting</h2>
                        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                            {environments.map((env) => (
                                <button
                                    key={env.id}
                                    onClick={() => { playClick(); setSelectedEnvironment(env.id); }}
                                    className={`glass-pill flex items-center gap-3 justify-center ${selectedEnvironment === env.id ? 'glass-pill--active' : ''}`}
                                >
                                    <img src={env.icon} alt="" className="w-7 h-7 object-contain" onError={hideOnError} />
                                </button>
                            ))}
                        </div>
                    </section>

                    {/* Voice */}
                    <section className="mb-8">
                        <h2 className="section-title">Voice</h2>
                        <div className="grid grid-cols-2 gap-3">
                            <button
                                onClick={() => { playClick(); setSelectedVoice('female'); }}
                                className={`glass-pill ${selectedVoice === 'female' ? 'glass-pill--active' : ''}`}
                            >
                                Female Voice
                            </button>
                            <button
                                onClick={() => { playClick(); setSelectedVoice('male'); }}
                                className={`glass-pill ${selectedVoice === 'male' ? 'glass-pill--active' : ''}`}
                            >
                                Male Voice
                            </button>
                        </div>
                    </section>

                    {/* CTA */}
                    <div className="text-center pt-4">
                        <button onClick={handleStartLearning} className="btn-apple">
                            <Scales className="w-[18px] h-[18px]" stroke="#ffffff" />
                            Start consultation
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none">
                                <path d="M5 12h14M13 6l6 6-6 6" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
                            </svg>
                        </button>
                        <p className="mt-5 text-[11px] uppercase tracking-[0.22em]" style={{ color: 'var(--ink-mute)' }}>
                            Every answer cites its article · Oylan LLM
                        </p>
                    </div>
                </div>

                {/* Disclaimer */}
                <p className="mt-8 max-w-2xl mx-auto text-center text-[12.5px] leading-relaxed" style={{ color: 'var(--ink-mute)' }}>
                    For information only. This assistant explains Kazakhstan law and is not a
                    substitute for a licensed advocate. In an emergency, call <span style={{ color: 'var(--kz-sky-strong)', fontWeight: 600 }}>102</span>.
                </p>
            </main>

            {/* Footer */}
            <footer className="relative z-10 pb-10 px-6">
                <div className="max-w-3xl mx-auto glass-surface--soft p-6 text-center">
                    <div className="flex items-center justify-center mb-2">
                        <img
                            src="/issai logo.png"
                            alt="ISSAI Logo"
                            className="h-8 w-auto mr-3"
                            onError={(e) => { e.target.style.display = 'none'; }}
                        />
                        <div className="text-left">
                            <h3 className="font-sf-display text-[13px]" style={{ color: 'var(--ink)' }}>
                                Institute of Smart Systems and Artificial Intelligence
                            </h3>
                            <p className="text-[11px]" style={{ color: 'var(--ink-dim)' }}>Nazarbayev University</p>
                        </div>
                    </div>
                    <p className="text-[11px] mt-3" style={{ color: 'var(--ink-mute)' }}>
                        Grounded in public RK legal sources · adilet.zan.kz · egov.kz
                    </p>
                    <p className="text-[10px] uppercase tracking-[0.22em] mt-2" style={{ color: 'var(--ink-mute)' }}>
                        © 2026 ISSAI Avatar · Legal Companion
                    </p>
                </div>
            </footer>
        </div>
    );
};
