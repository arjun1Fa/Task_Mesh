import React from 'react'

interface ClusterCapacityProps {
  totalNodes: number
  usedCpuCores: number
  totalCpuCores: number
  usedRamGb: number
  totalRamGb: number
  activeSlots: number
  totalSlots: number
}

export const ClusterCapacity: React.FC<ClusterCapacityProps> = ({
  totalNodes,
  usedCpuCores,
  totalCpuCores,
  usedRamGb,
  totalRamGb,
  activeSlots,
  totalSlots,
}) => {
  const cpuPct = totalCpuCores > 0 ? Math.round((usedCpuCores / totalCpuCores) * 100) : 0
  const ramPct = totalRamGb > 0 ? Math.round((usedRamGb / totalRamGb) * 100) : 0
  const slotsPct = totalSlots > 0 ? Math.round((activeSlots / totalSlots) * 100) : 0

  const size = 130
  const center = size / 2

  // Ring 1 (Outer - CPU, Red)
  const r1 = 52
  const circ1 = 2 * Math.PI * r1
  const dash1 = (Math.min(100, Math.max(0, cpuPct)) / 100) * circ1

  // Ring 2 (Middle - RAM, Violet)
  const r2 = 42
  const circ2 = 2 * Math.PI * r2
  const dash2 = (Math.min(100, Math.max(0, ramPct)) / 100) * circ2

  // Ring 3 (Inner - Slots, Cyan)
  const r3 = 32
  const circ3 = 2 * Math.PI * r3
  const dash3 = (Math.min(100, Math.max(0, slotsPct)) / 100) * circ3

  return (
    <div style={{ width: '100%', height: '100%', display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
      <div style={{ fontSize: '0.9rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '0.85rem' }}>
        Cluster Capacity
      </div>

      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '1.25rem', flex: 1 }}>
        {/* Concentric Multi-Ring Donut Gauge */}
        <div style={{ position: 'relative', width: size, height: size, flexShrink: 0 }}>
          <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`}>
            <defs>
              <filter id="capacityGlow" x="-20%" y="-20%" width="140%" height="140%">
                <feGaussianBlur stdDeviation="2.5" result="blur" />
                <feMerge>
                  <feMergeNode in="blur" />
                  <feMergeNode in="SourceGraphic" />
                </feMerge>
              </filter>
            </defs>

            {/* Background Tracks */}
            <circle cx={center} cy={center} r={r1} fill="none" stroke="rgba(255, 255, 255, 0.05)" strokeWidth={7} />
            <circle cx={center} cy={center} r={r2} fill="none" stroke="rgba(255, 255, 255, 0.05)" strokeWidth={6} />
            <circle cx={center} cy={center} r={r3} fill="none" stroke="rgba(255, 255, 255, 0.05)" strokeWidth={5} />

            {/* Outer Ring: CPU (Neon Red) */}
            <circle
              cx={center}
              cy={center}
              r={r1}
              fill="none"
              stroke="#ff334b"
              strokeWidth={7}
              strokeDasharray={`${dash1} ${circ1 - dash1}`}
              strokeDashoffset={circ1 / 4}
              strokeLinecap="round"
              filter="url(#capacityGlow)"
              style={{ transition: 'stroke-dasharray 0.4s ease' }}
            />

            {/* Middle Ring: RAM (Violet) */}
            <circle
              cx={center}
              cy={center}
              r={r2}
              fill="none"
              stroke="#a855f7"
              strokeWidth={6}
              strokeDasharray={`${dash2} ${circ2 - dash2}`}
              strokeDashoffset={circ2 / 4}
              strokeLinecap="round"
              style={{ transition: 'stroke-dasharray 0.4s ease' }}
            />

            {/* Inner Ring: Slots (Cyan) */}
            <circle
              cx={center}
              cy={center}
              r={r3}
              fill="none"
              stroke="#06b6d4"
              strokeWidth={5}
              strokeDasharray={`${dash3} ${circ3 - dash3}`}
              strokeDashoffset={circ3 / 4}
              strokeLinecap="round"
              style={{ transition: 'stroke-dasharray 0.4s ease' }}
            />
          </svg>

          {/* Centered Total Nodes Label */}
          <div
            style={{
              position: 'absolute',
              inset: 0,
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              justifyContent: 'center',
              textAlign: 'center',
            }}
          >
            <span className="mono" style={{ fontSize: '1.45rem', fontWeight: 800, color: '#ffffff', lineHeight: 1 }}>
              {totalNodes}
            </span>
            <span style={{ fontSize: '0.66rem', color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.06em', marginTop: '2px', fontWeight: 600 }}>
              Nodes
            </span>
          </div>
        </div>

        {/* Legend Metrics List with Exact Percentages */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem', flex: 1, minWidth: 150 }}>
          {/* CPU Allocation */}
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: '0.78rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <span style={{ width: 8, height: 8, borderRadius: '50%', backgroundColor: '#ff334b', flexShrink: 0, boxShadow: '0 0 6px #ff334b' }} />
              <span style={{ color: 'var(--text-secondary)' }}>CPU ({usedCpuCores}/{totalCpuCores})</span>
            </div>
            <span className="mono" style={{ fontWeight: 700, color: 'var(--text-primary)' }}>
              {cpuPct}%
            </span>
          </div>

          {/* RAM Allocation */}
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: '0.78rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <span style={{ width: 8, height: 8, borderRadius: '50%', backgroundColor: '#a855f7', flexShrink: 0, boxShadow: '0 0 6px #a855f7' }} />
              <span style={{ color: 'var(--text-secondary)' }}>RAM ({usedRamGb}/{totalRamGb} GB)</span>
            </div>
            <span className="mono" style={{ fontWeight: 700, color: 'var(--text-primary)' }}>
              {ramPct}%
            </span>
          </div>

          {/* Slots Allocation */}
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: '0.78rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <span style={{ width: 8, height: 8, borderRadius: '50%', backgroundColor: '#06b6d4', flexShrink: 0, boxShadow: '0 0 6px #06b6d4' }} />
              <span style={{ color: 'var(--text-secondary)' }}>Slots ({activeSlots}/{totalSlots})</span>
            </div>
            <span className="mono" style={{ fontWeight: 700, color: 'var(--text-primary)' }}>
              {slotsPct}%
            </span>
          </div>
        </div>
      </div>
    </div>
  )
}
