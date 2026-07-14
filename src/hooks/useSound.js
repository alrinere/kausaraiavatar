import { useEffect, useRef } from 'react';

export function useSound(src, { volume = 0.5 } = {}) {
    const audioRef = useRef(null);

    useEffect(() => {
        if (!src) return;
        const audio = new Audio(src);
        audio.volume = volume;
        audio.preload = 'auto';
        audioRef.current = audio;
        return () => { audioRef.current = null; };
    }, [src]);

    useEffect(() => {
        if (audioRef.current) audioRef.current.volume = volume;
    }, [volume]);

    return () => {
        const a = audioRef.current;
        if (!a) return;
        const clone = a.cloneNode();
        clone.volume = a.volume;
        clone.play().catch(() => {});
    };
}
