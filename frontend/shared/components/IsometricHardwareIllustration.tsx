import React from 'react'

export const IsometricHardwareIllustration: React.FC<{ size?: number }> = ({ size = 180 }) => {
  return (
    <div
      style={{
        position: 'relative',
        width: size,
        height: size * 0.75,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
      }}
    >
      <svg
        width={size}
        height={size * 0.75}
        viewBox="0 0 200 150"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        style={{ overflow: 'visible' }}
      >
        <defs>
          <radialGradient id="laptopGlow" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="#ff334b" stopOpacity="0.5" />
            <stop offset="70%" stopColor="#ff334b" stopOpacity="0.1" />
            <stop offset="100%" stopColor="#ff334b" stopOpacity="0" />
          </radialGradient>

          <linearGradient id="laptopScreenGrad" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#2a121c" />
            <stop offset="100%" stopColor="#0a080d" />
          </linearGradient>

          <linearGradient id="laptopBaseGrad" x1="0%" y1="0%" x2="0%" y2="100%">
            <stop offset="0%" stopColor="#2d1623" />
            <stop offset="100%" stopColor="#110d17" />
          </linearGradient>

          <filter id="neonLaptopRed" x="-20%" y="-20%" width="140%" height="140%">
            <feGaussianBlur stdDeviation="2.5" result="blur" />
            <feMerge>
              <feMergeNode in="blur" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        </defs>

        {/* Red Volumetric Floor Aura */}
        <ellipse cx="110" cy="115" rx="75" ry="25" fill="url(#laptopGlow)" />

        {/* Floor Horizon Grid Lines */}
        <line x1="20" y1="115" x2="180" y2="115" stroke="#ff334b" strokeWidth="0.8" strokeOpacity="0.25" />
        <ellipse cx="110" cy="115" rx="65" ry="20" stroke="#ff334b" strokeWidth="1" strokeOpacity="0.4" strokeDasharray="4 3" />

        {/* Laptop Keyboard Base / Lower Deck */}
        <polygon
          points="95,88 165,108 115,134 45,114"
          fill="url(#laptopBaseGrad)"
          stroke="#ff334b"
          strokeWidth="1.8"
        />
        <polygon
          points="45,114 115,134 115,140 45,120"
          fill="#0c0a10"
          stroke="#ff334b"
          strokeWidth="1.2"
        />
        <polygon
          points="115,134 165,108 165,114 115,140"
          fill="#160e18"
          stroke="#ff334b"
          strokeWidth="1.2"
        />

        {/* Keyboard Key Area Grid */}
        <polygon
          points="92,94 145,110 115,124 62,108"
          fill="rgba(255, 51, 75, 0.08)"
          stroke="#ff334b"
          strokeWidth="0.8"
          strokeOpacity="0.6"
          strokeDasharray="2 2"
        />

        {/* Trackpad */}
        <polygon
          points="95,120 114,126 104,132 85,126"
          fill="rgba(255, 51, 75, 0.2)"
          stroke="#ff334b"
          strokeWidth="1"
        />

        {/* Tilted Display Lid / Screen */}
        <polygon
          points="95,30 165,50 165,108 95,88"
          fill="url(#laptopScreenGrad)"
          stroke="#ff334b"
          strokeWidth="2"
          filter="url(#neonLaptopRed)"
        />
        {/* Screen Bezel Inset */}
        <polygon
          points="102,40 158,56 158,100 102,84"
          fill="#08060b"
          stroke="#ff334b"
          strokeWidth="1"
          strokeOpacity="0.6"
        />

        {/* Glowing Red TaskMesh 3-Layer Logo On Display */}
        <g transform="translate(118, 56) scale(0.75)" filter="url(#neonLaptopRed)">
          <polygon points="18,0 36,10 18,20 0,10" fill="rgba(255, 51, 75, 0.4)" stroke="#ff334b" strokeWidth="2" />
          <polygon points="18,9 36,19 18,29 0,19" fill="rgba(255, 51, 75, 0.25)" stroke="#ff334b" strokeWidth="1.8" />
          <polygon points="18,18 36,28 18,38 0,28" fill="rgba(255, 51, 75, 0.15)" stroke="#ff334b" strokeWidth="1.5" />
        </g>
      </svg>
    </div>
  )
}
