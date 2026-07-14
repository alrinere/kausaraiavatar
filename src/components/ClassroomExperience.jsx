import {
    CameraControls,
    ContactShadows,
    Text,
    useGLTF,
} from "@react-three/drei";
import { Suspense, useEffect, useRef, useState } from "react";
import { useControls, folder } from "leva";
import { useChat } from "../hooks/useChat";
import { Avatar } from "./Avatar";
import * as THREE from "three";

// Solid background tint per environment
const SceneBackground = ({ color = "#253a2b" }) => (
    <color attach="background" args={[color]} />
);

// Loading dots shown when the AI is thinking
const Dots = (props) => {
    const { loading } = useChat();
    const [loadingText, setLoadingText] = useState("");
    useEffect(() => {
        if (loading) {
            const interval = setInterval(() => {
                setLoadingText((prev) => (prev.length > 2 ? "." : prev + "."));
            }, 800);
            return () => clearInterval(interval);
        } else {
            setLoadingText("");
        }
    }, [loading]);
    if (!loading) return null;
    return (
        <group {...props}>
            <Text fontSize={0.14} anchorX={"left"} anchorY={"bottom"}>
                {loadingText}
                <meshBasicMaterial attach="material" color="white" />
            </Text>
        </group>
    );
};

// ---------------------------------------------------------------------------
// ENVIRONMENTS — each entry loads a GLB and can be nudged per-scene.
// Tune targetHeight, posX, posZ, rotY if the avatar isn't standing where you want.
// ---------------------------------------------------------------------------
// Each environment carries its own `avatar` block: where the avatar should
// stand IN THAT ROOM. Tune it live with the "Avatar (drag to place)" sliders
// in the top-right panel, then paste the numbers you like back in here.
//   posX/posZ  — move around the floor      rotY   — turn to face the camera
//   posY       — raise / lower              scale  — match the room's scale
const environmentModels = {
    classroom: {
        path: "/environments/classroom.glb",
        targetHeight: 3.5,
        posX: 0,
        posY: 0.0,
        posZ: 3,
        rotY: 0,
        background: "#253a2b",
        // Fallback if the chosen model isn't in avatarByModel below.
        avatar: { posX: 0.6, posY: 0.0, posZ: 2.8, rotY: -0.50, scale: 1.40 },
        avatarByModel: {
            '/models/avatar.glb':     { posX: 0.6, posY: 0.0, posZ: 2.8, rotY: -0.50, scale: 1.40 },
            '/models/aspandiyar.glb': { posX: 0.6, posY: 0.0, posZ: 2.8, rotY: -0.05, scale: 1.40 },
            '/models/batyr.glb':      { posX: 0.6, posY: 0.0, posZ: 3.0, rotY:  2.55, scale: 0.75 },
        },
    },
    office: {
        path: "/environments/office.glb",
        targetHeight: 16.0,
        posX: -1.2,
        posY: -2.0,
        posZ: -1.0,
        rotY: 0.15,
        background: "#0e0e12",
        avatar: { posX: 13.1, posY: 4.3, posZ: 11.8, rotY: 1.45, scale: 1.40 },
        avatarByModel: {
            '/models/avatar.glb':     { posX: 13.1, posY: 4.3, posZ: 11.8, rotY:  1.45, scale: 1.40 },
            '/models/aspandiyar.glb': { posX: 13.1, posY: 4.3, posZ: 11.8, rotY:  1.75, scale: 1.40 },
            '/models/batyr.glb':      { posX: 13.1, posY: 4.3, posZ: 11.8, rotY: -1.90, scale: 0.60 },
        },
    },
    living_room: {
        path: "/environments/living_room.glb",
        targetHeight: 9.0,
        posX: -4.0,
        posY: -3.7,
        posZ: -4.7,
        rotY: -0.5,
        background: "#7bb1e8",
        // At Home: camera is lowered per-room in ClassroomExperience below.
        avatar: { posX: -0.1, posY: -2.2, posZ: -3.2, rotY: 0.80, scale: 1.15 },
        avatarByModel: {
            '/models/avatar.glb':     { posX: -0.1, posY: -2.2, posZ: -3.2, rotY:  0.80, scale: 1.15 },
            '/models/aspandiyar.glb': { posX: -0.1, posY: -2.2, posZ: -3.2, rotY:  0.85, scale: 1.20 },
            '/models/batyr.glb':      { posX: -0.1, posY: -2.2, posZ: -3.2, rotY: -3.10, scale: 0.60 },
        },
    },
};

// Generic GLB scene loader with auto-scale + live Leva tuning
const GlbScene = ({ envId, config }) => {
    const gltf = useGLTF(config.path);
    const groupRef = useRef();

    // Live-tunable controls — one Leva folder per environment.
    // Numbers below are seeded from the config; drag them in the top-right panel.
    const { targetHeight, posX, posY, posZ, rotY } = useControls(
        `Environment: ${envId}`,
        {
            targetHeight: { value: config.targetHeight, min: 1, max: 100, step: 0.5, label: 'Size' },
            posX:         { value: config.posX,         min: -80, max: 80, step: 0.25, label: 'X (left / right)' },
            posY:         { value: config.posY || 0,    min: -20, max: 20, step: 0.1,  label: 'Y (down / up)' },
            posZ:         { value: config.posZ,         min: -80, max: 80, step: 0.25, label: 'Z (fwd / back)' },
            rotY:         { value: config.rotY,         min: -Math.PI, max: Math.PI, step: 0.05, label: 'Rotation' },
        },
        [envId]
    );

    useEffect(() => {
        if (!groupRef.current || !gltf.scene) return;

        // Reset transform, measure raw bounds
        groupRef.current.position.set(0, 0, 0);
        groupRef.current.scale.set(1, 1, 1);
        groupRef.current.rotation.set(0, 0, 0);
        groupRef.current.updateMatrixWorld(true);
        const raw = new THREE.Box3().setFromObject(groupRef.current);
        const size = raw.getSize(new THREE.Vector3());

        // Uniform scale so the scene reaches the configured height
        const scale = (targetHeight || 3.5) / (size.y || 1);
        groupRef.current.scale.setScalar(scale);
        groupRef.current.rotation.y = rotY || 0;
        groupRef.current.updateMatrixWorld(true);

        // Center X/Z on avatar, drop floor to y=0, then apply live offsets
        const scaled = new THREE.Box3().setFromObject(groupRef.current);
        const center = scaled.getCenter(new THREE.Vector3());
        groupRef.current.position.x = -center.x + (posX || 0);
        groupRef.current.position.z = -center.z + (posZ || 0);
        groupRef.current.position.y = -scaled.min.y + (posY || 0);
    }, [gltf.scene, targetHeight, posX, posY, posZ, rotY]);

    return (
        <group ref={groupRef}>
            <primitive object={gltf.scene} />
        </group>
    );
};

export const ClassroomExperience = ({ userAvatar, selectedEnvironment = "classroom" }) => {
    const cameraControls = useRef();
    const { cameraZoomed } = useChat();
    const envConfig = environmentModels[selectedEnvironment] || environmentModels.classroom;

    // Avaturn models need a slight base rotation correction so they face front.
    const needsRotationFix =
        userAvatar?.includes('azat') ||
        userAvatar?.includes('aspandiyar') || userAvatar?.includes('batyr') ||
        userAvatar?.includes('mamyrbek') || userAvatar?.includes('galamaddin') ||
        userAvatar?.includes('avatar.glb');

    // ---- Live avatar placement — seeded per-advisor per-room. Each room's
    // `avatarByModel[userAvatar]` block overrides the shared `avatar` fallback
    // so Connor, Gavin and Kara each keep their own X/Y/Z/rot/scale. Drag the
    // sliders in the top-right panel, then paste the values back into the
    // corresponding block in `environmentModels` above to persist them.
    // Re-seeds when you switch room or advisor. ----
    const av = envConfig.avatarByModel?.[userAvatar] || envConfig.avatar || {};
    const { avPosX, avPosY, avPosZ, avRotY, avScale } = useControls(
        'Avatar (drag to place)',
        {
            avPosX:  { value: av.posX ?? 0, min: -30, max: 30, step: 0.1, label: 'X (left / right)' },
            avPosY:  { value: av.posY ?? 0, min: -15, max: 15, step: 0.1, label: 'Y (down / up)' },
            avPosZ:  { value: av.posZ ?? 0, min: -30, max: 30, step: 0.1, label: 'Z (fwd / back)' },
            avRotY:  { value: av.rotY ?? (needsRotationFix ? 0.5 : 0), min: -Math.PI, max: Math.PI, step: 0.05, label: 'Rotation' },
            avScale: { value: av.scale ?? 1, min: 0.1, max: 5, step: 0.05, label: 'Scale' },
        },
        [userAvatar, selectedEnvironment]
    );

    // Per-room camera framing: always face the placed avatar. The camera sits
    // `wideDist` metres in front of the avatar (respecting its Y-rotation) at
    // head height, and looks at the avatar's head. `wideDist` / eye offsets
    // let each room tune how tight the shot is.
    const cameraFramingPresets = {
        classroom:   { wideDist: 4.5, wideYAbove: 1.7, targetYAbove: 1.3, zoomDist: 1.4, zoomYAbove: 1.6 },
        office:      { wideDist: 5.5, wideYAbove: 1.7, targetYAbove: 1.4, zoomDist: 1.4, zoomYAbove: 1.6 },
        living_room: { wideDist: 3.5, wideYAbove: 1.5, targetYAbove: 1.2, zoomDist: 1.3, zoomYAbove: 1.4 },
    };
    const framingCfg = cameraFramingPresets[selectedEnvironment] || cameraFramingPresets.classroom;

    // Seed from the same per-advisor block so the camera frames the actual
    // avatar's placement, not the fallback.
    const seedAv = envConfig.avatarByModel?.[userAvatar] || envConfig.avatar || { posX: 0, posY: 0, posZ: 0, rotY: 0 };

    const framing = (() => {
        // Camera-in-front vector: place the camera on the side the avatar
        // faces. The Avaturn / Sketchfab rigs we're using treat rotY as
        // yaw with the model's face on the +Z side after rotation, so we
        // walk out along (+sin, +cos).
        const fwdX = Math.sin(seedAv.rotY || 0);
        const fwdZ = Math.cos(seedAv.rotY || 0);
        const wide = [
            seedAv.posX + framingCfg.wideDist * fwdX,
            seedAv.posY + framingCfg.wideYAbove,
            seedAv.posZ + framingCfg.wideDist * fwdZ,
            seedAv.posX,
            seedAv.posY + framingCfg.targetYAbove,
            seedAv.posZ,
        ];
        const zoom = [
            seedAv.posX + framingCfg.zoomDist * fwdX,
            seedAv.posY + framingCfg.zoomYAbove,
            seedAv.posZ + framingCfg.zoomDist * fwdZ,
            seedAv.posX,
            seedAv.posY + framingCfg.zoomYAbove,
            seedAv.posZ,
        ];
        return { wide, zoom };
    })();

    useEffect(() => {
        cameraControls.current.setLookAt(...framing.wide);
    }, [selectedEnvironment, userAvatar]);

    useEffect(() => {
        cameraControls.current.setLookAt(...(cameraZoomed ? framing.zoom : framing.wide), true);
    }, [cameraZoomed, selectedEnvironment, userAvatar]);

    return (
        <>
            <SceneBackground color={envConfig.background} />
            <CameraControls ref={cameraControls} />
            <ContactShadows position={[avPosX, avPosY, avPosZ]} opacity={0.45} scale={5} blur={2.4} />

            {/* Scene lighting */}
            <ambientLight intensity={0.55} color="#fdf5e6" />
            <directionalLight
                position={[5, 8, 4]}
                intensity={1.0}
                castShadow
                shadow-mapSize-width={2048}
                shadow-mapSize-height={2048}
            />
            <pointLight position={[-3, 4, -3]} intensity={0.4} color="#fff2d1" />

            {/* Environment */}
            <Suspense fallback={
                <Text position={[0, 1, 0]} fontSize={0.3} color="white">
                    Loading Environment...
                </Text>
            }>
                <GlbScene envId={selectedEnvironment} config={envConfig} />
            </Suspense>

            {/* User's avatar */}
            <Suspense fallback={
                <mesh position={[0, 0.85, 0]}>
                    <boxGeometry args={[0.4, 1.7, 0.3]} />
                    <meshLambertMaterial color="#4A90E2" />
                </mesh>
            }>
                <Avatar
                    modelPath={userAvatar}
                    position={[avPosX, avPosY, avPosZ]}
                    scale={avScale}
                    rotation={[0, avRotY, 0]}
                />
            </Suspense>

            <Dots position={[0.4, 1.8, 0]} />
        </>
    );
};
