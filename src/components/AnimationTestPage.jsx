import { useState, useEffect, useRef, useCallback } from 'react';
import { Canvas } from '@react-three/fiber';
import { OrbitControls, useGLTF, useAnimations } from '@react-three/drei';
import { useNavigate } from 'react-router-dom';

// Test Avatar Component
function TestAvatar({ currentAnimation, onAnimationsLoaded }) {
    const group = useRef();
    const { nodes, materials, scene } = useGLTF('/models/64f1a714fe61576b46f27ca2.glb');
    const { animations } = useGLTF('/models/animations.glb');
    // Load new animations
    const { animations: newAnim2 } = useGLTF('/models/new-animations/Talking_2.glb');
    const { animations: newAnim3 } = useGLTF('/models/new-animations/Talking_3.glb');
    const { animations: newAnim4 } = useGLTF('/models/new-animations/Talking_4.glb');

    // Combine all animations
    const allAnimations = [...animations, ...newAnim2, ...newAnim3, ...newAnim4];
    const { actions } = useAnimations(allAnimations, group);

    useEffect(() => {
        if (allAnimations && allAnimations.length > 0) {
            console.log('🎭 All available animations:', allAnimations.map(a => a.name));
            onAnimationsLoaded(allAnimations);
        }
    }, [allAnimations, onAnimationsLoaded]);

    useEffect(() => {
        if (!currentAnimation || !actions[currentAnimation]) {
            console.warn('Animation not found:', currentAnimation);
            return;
        }

        console.log('▶️ Playing animation:', currentAnimation);

        // Stop all animations
        Object.keys(actions).forEach(key => {
            if (actions[key]) actions[key].stop();
        });

        // Play selected animation
        actions[currentAnimation].reset().fadeIn(0.5).play();

        return () => {
            if (actions[currentAnimation]) {
                actions[currentAnimation].fadeOut(0.5);
            }
        };
    }, [currentAnimation, actions]);

    // Check if this is a ReadyPlayerMe style avatar
    const hasSpecificNodes = nodes.Hips && nodes.Wolf3D_Body && nodes.EyeLeft;

    return (
        <group ref={group} dispose={null}>
            {hasSpecificNodes ? (
                <>
                    <primitive object={nodes.Hips} />
                    {nodes.Wolf3D_Body && (
                        <skinnedMesh
                            geometry={nodes.Wolf3D_Body.geometry}
                            material={materials.Wolf3D_Body}
                            skeleton={nodes.Wolf3D_Body.skeleton}
                        />
                    )}
                    {nodes.Wolf3D_Outfit_Bottom && (
                        <skinnedMesh
                            geometry={nodes.Wolf3D_Outfit_Bottom.geometry}
                            material={materials.Wolf3D_Outfit_Bottom}
                            skeleton={nodes.Wolf3D_Outfit_Bottom.skeleton}
                        />
                    )}
                    {nodes.Wolf3D_Outfit_Footwear && (
                        <skinnedMesh
                            geometry={nodes.Wolf3D_Outfit_Footwear.geometry}
                            material={materials.Wolf3D_Outfit_Footwear}
                            skeleton={nodes.Wolf3D_Outfit_Footwear.skeleton}
                        />
                    )}
                    {nodes.Wolf3D_Outfit_Top && (
                        <skinnedMesh
                            geometry={nodes.Wolf3D_Outfit_Top.geometry}
                            material={materials.Wolf3D_Outfit_Top}
                            skeleton={nodes.Wolf3D_Outfit_Top.skeleton}
                        />
                    )}
                    {nodes.Wolf3D_Hair && (
                        <skinnedMesh
                            geometry={nodes.Wolf3D_Hair.geometry}
                            material={materials.Wolf3D_Hair}
                            skeleton={nodes.Wolf3D_Hair.skeleton}
                        />
                    )}
                    {nodes.EyeLeft && (
                        <skinnedMesh
                            geometry={nodes.EyeLeft.geometry}
                            material={materials.Wolf3D_Eye}
                            skeleton={nodes.EyeLeft.skeleton}
                            morphTargetDictionary={nodes.EyeLeft.morphTargetDictionary}
                            morphTargetInfluences={nodes.EyeLeft.morphTargetInfluences}
                        />
                    )}
                    {nodes.EyeRight && (
                        <skinnedMesh
                            geometry={nodes.EyeRight.geometry}
                            material={materials.Wolf3D_Eye}
                            skeleton={nodes.EyeRight.skeleton}
                            morphTargetDictionary={nodes.EyeRight.morphTargetDictionary}
                            morphTargetInfluences={nodes.EyeRight.morphTargetInfluences}
                        />
                    )}
                    {nodes.Wolf3D_Head && (
                        <skinnedMesh
                            geometry={nodes.Wolf3D_Head.geometry}
                            material={materials.Wolf3D_Skin}
                            skeleton={nodes.Wolf3D_Head.skeleton}
                            morphTargetDictionary={nodes.Wolf3D_Head.morphTargetDictionary}
                            morphTargetInfluences={nodes.Wolf3D_Head.morphTargetInfluences}
                        />
                    )}
                    {nodes.Wolf3D_Teeth && (
                        <skinnedMesh
                            geometry={nodes.Wolf3D_Teeth.geometry}
                            material={materials.Wolf3D_Teeth}
                            skeleton={nodes.Wolf3D_Teeth.skeleton}
                            morphTargetDictionary={nodes.Wolf3D_Teeth.morphTargetDictionary}
                            morphTargetInfluences={nodes.Wolf3D_Teeth.morphTargetInfluences}
                        />
                    )}
                </>
            ) : (
                <primitive object={scene} />
            )}
        </group>
    );
}

export const AnimationTestPage = () => {
    const navigate = useNavigate();
    const [currentAnimation, setCurrentAnimation] = useState('Idle');
    const [allAnimations, setAllAnimations] = useState([]);
    const [isLoading, setIsLoading] = useState(true);

    // Callback to receive animations from TestAvatar component
    const handleAnimationsLoaded = useCallback((animations) => {
        const animationNames = animations.map(a => a.name);
        setAllAnimations(animationNames);
        console.log('📋 Loaded animations:', animationNames);

        // Set first animation as default if current is not found
        if (animationNames.length > 0 && !animationNames.includes(currentAnimation)) {
            setCurrentAnimation(animationNames[0]);
        }
        setIsLoading(false);
    }, [currentAnimation]);

    // Whitelist animations we want to test
    const testAnimations = [
        'Talking_0',
        'Talking_1',
        'F_Talking_Variations_001',
        'F_Talking_Variations_004',
        'F_Talking_Variations_005',
        'Idle'
    ];

    return (
        <div className="min-h-screen bg-gradient-to-br from-gray-900 via-purple-900 to-indigo-900 text-white">
            {/* Header */}
            <header className="p-6 border-b border-white/10">
                <div className="max-w-7xl mx-auto flex justify-between items-center">
                    <div>
                        <h1 className="text-3xl font-bold bg-gradient-to-r from-blue-400 to-purple-400 bg-clip-text text-transparent">
                            🎭 Animation Test Page
                        </h1>
                        <p className="text-gray-400 mt-2">Test and compare avatar animations</p>
                    </div>
                    <button
                        onClick={() => navigate('/')}
                        className="px-6 py-2 bg-gray-700 hover:bg-gray-600 rounded-lg transition-colors"
                    >
                        ← Back to Home
                    </button>
                </div>
            </header>

            <div className="max-w-7xl mx-auto p-6">
                <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">

                    {/* Left Panel - Animation Controls */}
                    <div className="lg:col-span-1 space-y-4">
                        {/* Current Animation Info */}
                        <div className="bg-white/10 backdrop-blur-lg rounded-2xl p-6 border border-white/20">
                            <h2 className="text-xl font-bold mb-4 flex items-center">
                                <span className="mr-2">▶️</span>
                                Current Animation
                            </h2>
                            <div className="bg-blue-500/20 border border-blue-500/40 rounded-lg p-4">
                                <p className="text-2xl font-mono text-blue-300">{currentAnimation}</p>
                            </div>
                        </div>

                        {/* Whitelist Test Animations */}
                        <div className="bg-white/10 backdrop-blur-lg rounded-2xl p-6 border border-white/20">
                            <h2 className="text-xl font-bold mb-4 flex items-center">
                                <span className="mr-2">✅</span>
                                Whitelist Animations
                            </h2>
                            <div className="space-y-2">
                                {testAnimations.map((anim) => {
                                    const exists = allAnimations.includes(anim);
                                    return (
                                        <button
                                            key={anim}
                                            onClick={() => exists && setCurrentAnimation(anim)}
                                            disabled={!exists}
                                            className={`w-full p-4 rounded-xl border-2 transition-all duration-300 text-left ${
                                                currentAnimation === anim
                                                    ? 'border-green-500 bg-green-500/20 scale-105'
                                                    : exists
                                                    ? 'border-white/20 bg-white/5 hover:border-white/40 hover:bg-white/10'
                                                    : 'border-red-500/20 bg-red-500/10 opacity-50 cursor-not-allowed'
                                            }`}
                                        >
                                            <div className="flex items-center justify-between">
                                                <span className="font-mono">{anim}</span>
                                                {!exists && <span className="text-red-400 text-xs">❌ Not Found</span>}
                                                {exists && currentAnimation === anim && <span className="text-green-400">▶️</span>}
                                            </div>
                                        </button>
                                    );
                                })}
                            </div>
                        </div>

                        {/* All Available Animations */}
                        <div className="bg-white/10 backdrop-blur-lg rounded-2xl p-6 border border-white/20">
                            <h2 className="text-xl font-bold mb-4 flex items-center">
                                <span className="mr-2">📋</span>
                                All Available ({allAnimations.length})
                            </h2>
                            <div className="space-y-2 max-h-96 overflow-y-auto">
                                {isLoading ? (
                                    <p className="text-gray-400">Loading animations...</p>
                                ) : allAnimations.length === 0 ? (
                                    <p className="text-red-400">No animations found!</p>
                                ) : (
                                    allAnimations.map((anim) => (
                                        <button
                                            key={anim}
                                            onClick={() => setCurrentAnimation(anim)}
                                            className={`w-full p-3 rounded-lg border transition-all text-left font-mono text-sm ${
                                                currentAnimation === anim
                                                    ? 'border-purple-500 bg-purple-500/20 text-purple-300'
                                                    : 'border-white/10 bg-white/5 hover:border-white/30 text-gray-300'
                                            }`}
                                        >
                                            {anim}
                                        </button>
                                    ))
                                )}
                            </div>
                        </div>
                    </div>

                    {/* Right Panel - 3D Preview */}
                    <div className="lg:col-span-2">
                        <div className="bg-white/10 backdrop-blur-lg rounded-2xl p-6 border border-white/20 h-[800px]">
                            <h2 className="text-xl font-bold mb-4 flex items-center">
                                <span className="mr-2">🎬</span>
                                3D Preview
                            </h2>
                            <div className="w-full h-full bg-gradient-to-b from-gray-900 to-black rounded-xl overflow-hidden">
                                <Canvas
                                    camera={{ position: [0, 1.5, 2.5], fov: 50 }}
                                    shadows
                                >
                                    {/* Lighting */}
                                    <ambientLight intensity={0.5} />
                                    <directionalLight
                                        position={[5, 5, 5]}
                                        intensity={1}
                                        castShadow
                                    />
                                    <spotLight
                                        position={[0, 3, 0]}
                                        intensity={0.5}
                                        angle={Math.PI / 6}
                                    />

                                    {/* Avatar */}
                                    <TestAvatar
                                        currentAnimation={currentAnimation}
                                        onAnimationsLoaded={handleAnimationsLoaded}
                                    />

                                    {/* Grid Floor */}
                                    <gridHelper args={[10, 10, 0x444444, 0x222222]} />

                                    {/* Controls */}
                                    <OrbitControls
                                        enableZoom={true}
                                        enablePan={true}
                                        minDistance={1}
                                        maxDistance={10}
                                        target={[0, 1, 0]}
                                    />
                                </Canvas>
                            </div>
                        </div>

                        {/* Instructions */}
                        <div className="mt-4 bg-blue-500/10 border border-blue-500/30 rounded-xl p-4">
                            <h3 className="font-bold text-blue-300 mb-2">📌 Instructions:</h3>
                            <ul className="text-sm text-gray-300 space-y-1">
                                <li>• Click on animation names to preview them</li>
                                <li>• Use mouse to rotate and zoom the 3D view</li>
                                <li>• Green buttons = currently playing animation</li>
                                <li>• Red/disabled buttons = animation not found in model</li>
                                <li>• Check console (F12) for detailed animation logs</li>
                            </ul>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    );
};
