import React from 'react'

export const IsometricClusterMesh: React.FC<{ size?: number }> = ({ size = 200 }) => {
  return (
    <div
      style={{
        position: 'relative',
        width: size,
        height: size,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
      }}
    >
      <svg
        width={size}
        height={size}
        viewBox="0 0 240 240"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        style={{ overflow: 'visible' }}
      >
        <defs>
          {/* Volumetric Red Atmosphere Glow */}
          <radialGradient id="meshRedGlow" cx="50%" cy="52%" r="48%">
            <stop offset="0%" stopColor="#ff334b" stopOpacity="0.45" />
            <stop offset="45%" stopColor="#ff334b" stopOpacity="0.18" />
            <stop offset="80%" stopColor="#ff334b" stopOpacity="0.05" />
            <stop offset="100%" stopColor="#ff334b" stopOpacity="0" />
          </radialGradient>

          {/* Central Cube Surface Gradients */}
          <linearGradient id="cubeTop" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#3d1822" />
            <stop offset="100%" stopColor="#15121b" />
          </linearGradient>
          <linearGradient id="cubeLeft" x1="0%" y1="0%" x2="0%" y2="100%">
            <stop offset="0%" stopColor="#25141f" />
            <stop offset="100%" stopColor="#0d0b13" />
          </linearGradient>
          <linearGradient id="cubeRight" x1="0%" y1="0%" x2="0%" y2="100%">
            <stop offset="0%" stopColor="#351623" />
            <stop offset="100%" stopColor="#110c16" />
          </linearGradient>

          {/* Satellite Cube Gradients */}
          <linearGradient id="satTop" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#361722" />
            <stop offset="100%" stopColor="#17121c" />
          </linearGradient>

          {/* Glowing Red Filter */}
          <filter id="neonGlowRed" x="-30%" y="-30%" width="160%" height="160%">
            <feGaussianBlur stdDeviation="3" result="blur" />
            <feMerge>
              <feMergeNode in="blur" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        </defs>

        {/* Ambient Floor Glow */}
        <circle cx="120" cy="140" r="90" fill="url(#meshRedGlow)" />

        {/* Floor Orbital Laser Rings */}
        <ellipse cx="120" cy="144" rx="88" ry="32" stroke="#ff334b" strokeWidth="1.2" strokeOpacity="0.4" strokeDasharray="5 4" />
        <ellipse cx="120" cy="144" rx="72" ry="26" stroke="#ff334b" strokeWidth="1.8" strokeOpacity="0.85" filter="url(#neonGlowRed)" />
        <ellipse cx="120" cy="144" rx="54" ry="19" stroke="#ff334b" strokeWidth="1" strokeOpacity="0.5" strokeDasharray="2 3" />

        {/* Laser Grid Coordinate Lines on Ground */}
        <line x1="32" y1="144" x2="208" y2="144" stroke="#ff334b" strokeWidth="0.8" strokeOpacity="0.3" />
        <line x1="120" y1="112" x2="120" y2="176" stroke="#ff334b" strokeWidth="0.8" strokeOpacity="0.3" />

        {/* Laser Network Connections to Satellites with Pulse Points */}
        <g stroke="#ff334b" strokeWidth="1.2" strokeOpacity="0.65" strokeDasharray="4 3">
          <line x1="120" y1="130" x2="44" y2="105" />
          <line x1="120" y1="130" x2="196" y2="105" />
          <line x1="120" y1="130" x2="75" y2="162" />
          <line x1="120" y1="130" x2="165" y2="164" />
        </g>

        {/* SATELLITE NODE 1 (Left Top) */}
        <g transform="translate(26, 88) scale(0.65)">
          <polygon points="28,0 56,16 28,32 0,16" fill="url(#satTop)" stroke="#ff334b" strokeWidth="1.8" />
          <polygon points="0,16 28,32 28,64 0,48" fill="url(#cubeLeft)" stroke="#ff334b" strokeWidth="1.2" strokeOpacity="0.8" />
          <polygon points="28,32 56,16 56,48 28,64" fill="url(#cubeRight)" stroke="#ff334b" strokeWidth="1.2" strokeOpacity="0.8" />
          <circle cx="28" cy="16" r="3.5" fill="#ff334b" />
          {/* LED indicators */}
          <line x1="6" y1="26" x2="22" y2="35" stroke="#06b6d4" strokeWidth="1.8" />
          <line x1="6" y1="36" x2="22" y2="45" stroke="#ff334b" strokeWidth="1.8" />
        </g>

        {/* SATELLITE NODE 2 (Right Top) */}
        <g transform="translate(180, 88) scale(0.65)">
          <polygon points="28,0 56,16 28,32 0,16" fill="url(#satTop)" stroke="#ff334b" strokeWidth="1.8" />
          <polygon points="0,16 28,32 28,64 0,48" fill="url(#cubeLeft)" stroke="#ff334b" strokeWidth="1.2" strokeOpacity="0.8" />
          <polygon points="28,32 56,16 56,48 28,64" fill="url(#cubeRight)" stroke="#ff334b" strokeWidth="1.2" strokeOpacity="0.8" />
          <circle cx="28" cy="16" r="3.5" fill="#10b981" />
          <line x1="6" y1="26" x2="22" y2="35" stroke="#10b981" strokeWidth="1.8" />
          <line x1="6" y1="36" x2="22" y2="45" stroke="#ff334b" strokeWidth="1.8" />
        </g>

        {/* SATELLITE NODE 3 (Left Bottom) */}
        <g transform="translate(56, 146) scale(0.6)">
          <polygon points="28,0 56,16 28,32 0,16" fill="url(#satTop)" stroke="#ff334b" strokeWidth="1.8" />
          <polygon points="0,16 28,32 28,64 0,48" fill="url(#cubeLeft)" stroke="#ff334b" strokeWidth="1.2" strokeOpacity="0.8" />
          <polygon points="28,32 56,16 56,48 28,64" fill="url(#cubeRight)" stroke="#ff334b" strokeWidth="1.2" strokeOpacity="0.8" />
          <line x1="6" y1="26" x2="22" y2="35" stroke="#a855f7" strokeWidth="1.8" />
        </g>

        {/* SATELLITE NODE 4 (Right Bottom) */}
        <g transform="translate(150, 148) scale(0.6)">
          <polygon points="28,0 56,16 28,32 0,16" fill="url(#satTop)" stroke="#ff334b" strokeWidth="1.8" />
          <polygon points="0,16 28,32 28,64 0,48" fill="url(#cubeLeft)" stroke="#ff334b" strokeWidth="1.2" strokeOpacity="0.8" />
          <polygon points="28,32 56,16 56,48 28,64" fill="url(#cubeRight)" stroke="#ff334b" strokeWidth="1.2" strokeOpacity="0.8" />
          <line x1="6" y1="26" x2="22" y2="35" stroke="#06b6d4" strokeWidth="1.8" />
        </g>

        {/* MAIN PRIMARY ORCHESTRATOR ISOMETRIC SERVER TOWER */}
        <g transform="translate(86, 52)">
          {/* Floating Glowing Red Crest (3 Stacked Layers) */}
          <g transform="translate(18, -26) scale(0.6)">
            <polygon points="24,0 48,14 24,28 0,14" fill="none" stroke="#ff334b" strokeWidth="2.5" filter="url(#neonGlowRed)" />
            <polygon points="24,6 48,20 24,34 0,20" fill="none" stroke="#ff334b" strokeWidth="2" strokeOpacity="0.8" />
            <polygon points="24,12 48,26 24,40 0,26" fill="none" stroke="#ff334b" strokeWidth="1.8" strokeOpacity="0.6" />
          </g>

          {/* Top Diamond Face */}
          <polygon points="34,0 68,20 34,40 0,20" fill="url(#cubeTop)" stroke="#ff334b" strokeWidth="2.5" />
          {/* Top Face Inner Inset */}
          <polygon points="34,8 56,20 34,32 12,20" fill="none" stroke="#ff334b" strokeWidth="1.5" strokeOpacity="0.8" />
          <circle cx="34" cy="20" r="4.5" fill="#ff334b" filter="url(#neonGlowRed)" />

          {/* Left Vertical Face (Server Blade Bays) */}
          <polygon points="0,20 34,40 34,92 0,72" fill="url(#cubeLeft)" stroke="#ff334b" strokeWidth="1.8" />
          {/* Glowing Server Blade Vent Slits */}
          <line x1="6" y1="34" x2="28" y2="47" stroke="#ff334b" strokeWidth="2.2" strokeLinecap="round" filter="url(#neonGlowRed)" />
          <line x1="6" y1="46" x2="28" y2="59" stroke="#ff334b" strokeWidth="2.2" strokeLinecap="round" filter="url(#neonGlowRed)" />
          <line x1="6" y1="58" x2="28" y2="71" stroke="#ff334b" strokeWidth="2.2" strokeLinecap="round" filter="url(#neonGlowRed)" />
          <line x1="6" y1="70" x2="28" y2="83" stroke="#ff334b" strokeWidth="2.2" strokeLinecap="round" filter="url(#neonGlowRed)" />

          {/* Right Vertical Face (Telemetry & Status LEDs) */}
          <polygon points="34,40 68,20 68,72 34,92" fill="url(#cubeRight)" stroke="#ff334b" strokeWidth="1.8" />
          {/* Matrix of LEDs */}
          <circle cx="42" cy="46" r="2.2" fill="#10b981" />
          <circle cx="50" cy="42" r="2.2" fill="#06b6d4" />
          <circle cx="58" cy="38" r="2.2" fill="#ff334b" />

          <circle cx="42" cy="58" r="2.2" fill="#ff334b" />
          <circle cx="50" cy="54" r="2.2" fill="#10b981" />
          <circle cx="58" cy="50" r="2.2" fill="#a855f7" />

          <circle cx="42" cy="70" r="2.2" fill="#10b981" />
          <circle cx="50" cy="66" r="2.2" fill="#10b981" />
          <circle cx="58" cy="62" r="2.2" fill="#06b6d4" />

          <circle cx="42" cy="82" r="2.2" fill="#06b6d4" />
          <circle cx="50" cy="78" r="2.2" fill="#ff334b" />
          <circle cx="58" cy="74" r="2.2" fill="#10b981" />
        </g>
      </svg>
    </div>
  )
}
