import React from 'react'
import {
  Layers,
  ArrowRight,
  Send,
  Clock,
  Cpu,
  Play,
  CheckCircle2,
  AlertTriangle,
  Zap,
  Activity
} from 'lucide-react'
import type { Task, NodeProfile } from '@shared/types'
import { CyberneticMeshWave } from './CyberneticMeshWave'

interface BottomFeaturePanelsProps {
  tasks: Task[]
  nodes: NodeProfile[]
  clusterStatus: string
  fairnessCv: number
}

export const BottomFeaturePanels: React.FC<BottomFeaturePanelsProps> = ({
  tasks,
  nodes,
  clusterStatus,
  fairnessCv,
}) => {
  // 1. Task Flow Active Stage Detection
  const hasRunning = tasks.some((t) => t.status === 'running')
  const hasPending = tasks.some((t) => t.status === 'pending' || t.status === 'scheduled')
  const completedCount = tasks.filter((t) => t.status === 'completed').length

  // Stages: Submit -> Queue -> Schedule -> Execute -> Complete
  const stages = [
    { id: 'submit', label: 'Submit', icon: Send, active: true },
    { id: 'queue', label: 'Queue', icon: Clock, active: hasPending || hasRunning },
    { id: 'schedule', label: 'Schedule', icon: Cpu, active: hasRunning },
    { id: 'execute', label: 'Execute', icon: Play, active: hasRunning },
    { id: 'complete', label: 'Complete', icon: CheckCircle2, active: completedCount > 0 },
  ]

  // 2. Inference Readiness Calculation
  const yoloNodes = nodes.filter((n) =>
    (n.capabilities?.supported_handlers || []).some((h) => h.includes('inference') || h.includes('yolo')) ||
    (n.capabilities?.tags || []).some((t) => t.toLowerCase().includes('yolo') || t.toLowerCase().includes('ai'))
  )
  const isYoloReady = yoloNodes.length > 0 || nodes.some((n) => n.status === 'online')

  // 3. Realistic System Health Metric (Operational Availability percentage)
  const onlineCount = nodes.filter((n) => n.status === 'online').length
  const totalCount = nodes.length
  const nodeAvailabilityPct = totalCount > 0 ? (onlineCount / totalCount) * 100 : 0
  const isHealthy = clusterStatus.toLowerCase() === 'healthy' || clusterStatus.toLowerCase() === 'online'
  const calculatedHealthPct = totalCount === 0
    ? '0.0'
    : isHealthy
    ? (nodeAvailabilityPct * 0.98 + (fairnessCv < 0.2 ? 0.7 : 0.2)).toFixed(1)
    : (nodeAvailabilityPct * 0.75).toFixed(1)

  const healthNum = parseFloat(calculatedHealthPct)

  return (
    <div className="grid grid-3" style={{ gap: '1.25rem', marginTop: '1.35rem' }}>
      {/* ============================================================== */}
      {/* SECTION A: Inference Workloads                                 */}
      {/* ============================================================== */}
      <div
        className="card"
        style={{
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'space-between',
          position: 'relative',
          overflow: 'hidden',
        }}
      >
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem', marginBottom: '0.45rem' }}>
            <div
              style={{
                width: 32,
                height: 32,
                borderRadius: 8,
                backgroundColor: 'rgba(255, 51, 75, 0.15)',
                border: '1px solid rgba(255, 51, 75, 0.35)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                color: '#ff334b',
                boxShadow: '0 0 12px rgba(255, 51, 75, 0.25)',
              }}
            >
              <Layers size={16} />
            </div>
            <h3 style={{ fontSize: '0.95rem', fontWeight: 700, color: 'var(--text-primary)' }}>
              Inference Workloads
            </h3>
          </div>
          <p style={{ fontSize: '0.78rem', color: 'var(--text-muted)', lineHeight: '1.45', marginBottom: '0.85rem' }}>
            Run AI models (e.g., YOLOv8n) with distributed offloading and result aggregation.
          </p>
        </div>

        {/* Premium Abstract 3D Model Inference Illustration */}
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '0.5rem 0' }}>
          <div style={{ position: 'relative', width: 150, height: 100, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
            <svg width="150" height="100" viewBox="0 0 150 100" fill="none">
              <defs>
                <radialGradient id="yoloGlow" cx="50%" cy="50%" r="50%">
                  <stop offset="0%" stopColor="#ff334b" stopOpacity="0.65" />
                  <stop offset="100%" stopColor="#ff334b" stopOpacity="0" />
                </radialGradient>
                <linearGradient id="yoloFaceTop" x1="0%" y1="0%" x2="100%" y2="100%">
                  <stop offset="0%" stopColor="#451a26" />
                  <stop offset="100%" stopColor="#1a0f16" />
                </linearGradient>
                <linearGradient id="yoloFaceLeft" x1="0%" y1="0%" x2="0%" y2="100%">
                  <stop offset="0%" stopColor="#2e131e" />
                  <stop offset="100%" stopColor="#0d080e" />
                </linearGradient>
                <linearGradient id="yoloFaceRight" x1="0%" y1="0%" x2="0%" y2="100%">
                  <stop offset="0%" stopColor="#3c1626" />
                  <stop offset="100%" stopColor="#120a11" />
                </linearGradient>
                <filter id="yoloRedGlow" x="-20%" y="-20%" width="140%" height="140%">
                  <feGaussianBlur stdDeviation="2" result="blur" />
                  <feMerge>
                    <feMergeNode in="blur" />
                    <feMergeNode in="SourceGraphic" />
                  </feMerge>
                </filter>
              </defs>

              {/* Ambient Red Glow Halo */}
              <ellipse cx="75" cy="68" rx="60" ry="22" fill="url(#yoloGlow)" />
              <ellipse cx="75" cy="68" rx="52" ry="16" stroke="#ff334b" strokeWidth="1.2" strokeOpacity="0.5" strokeDasharray="4 3" />

              {/* Base Pedestal Laser Grid */}
              <polygon points="75,54 118,68 75,82 32,68" fill="url(#yoloFaceTop)" stroke="#ff334b" strokeWidth="1.2" strokeOpacity="0.7" />
              <polygon points="32,68 75,82 75,90 32,76" fill="url(#yoloFaceLeft)" stroke="#ff334b" strokeWidth="1" strokeOpacity="0.5" />
              <polygon points="75,82 118,68 118,76 75,90" fill="url(#yoloFaceRight)" stroke="#ff334b" strokeWidth="1" strokeOpacity="0.5" />

              {/* Floating Monolithic Model Core */}
              <g transform="translate(0, -6)">
                <polygon points="75,20 110,32 75,44 40,32" fill="url(#yoloFaceTop)" stroke="#ff334b" strokeWidth="1.8" filter="url(#yoloRedGlow)" />
                <polygon points="40,32 75,44 75,64 40,52" fill="url(#yoloFaceLeft)" stroke="#ff334b" strokeWidth="1.4" />
                <polygon points="75,44 110,32 110,52 75,64" fill="url(#yoloFaceRight)" stroke="#ff334b" strokeWidth="1.4" />

                {/* YOLOv8n Neon Text on Left Face */}
                <text
                  x="48"
                  y="53"
                  fill="#ff334b"
                  fontSize="8.5"
                  fontFamily="var(--font-mono)"
                  fontWeight="800"
                  letterSpacing="0.06em"
                  transform="rotate(15 48 53) skewX(-18)"
                  filter="url(#yoloRedGlow)"
                >
                  YOLOv8n
                </text>

                {/* Status Indicator Pip */}
                <circle cx="92" cy="45" r="2.2" fill={isYoloReady ? '#10b981' : '#f59e0b'} />
              </g>
            </svg>
          </div>
        </div>

        {/* Model Readiness Footer */}
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', borderTop: '1px solid var(--border-subtle)', paddingTop: '0.75rem', marginTop: '0.5rem' }}>
          <span style={{ fontSize: '0.74rem', color: 'var(--text-muted)' }}>Workload engine</span>
          <span className="badge badge-emerald" style={{ fontSize: '0.7rem' }}>
            {isYoloReady ? 'YOLOv8 Ready' : 'Standby'}
          </span>
        </div>

        <CyberneticMeshWave />
      </div>

      {/* ============================================================== */}
      {/* SECTION B: Task Flow (Live)                                    */}
      {/* ============================================================== */}
      <div
        className="card"
        style={{
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'space-between',
          position: 'relative',
          overflow: 'hidden',
        }}
      >
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem', marginBottom: '0.45rem' }}>
            <div
              style={{
                width: 32,
                height: 32,
                borderRadius: 8,
                backgroundColor: 'rgba(255, 51, 75, 0.15)',
                border: '1px solid rgba(255, 51, 75, 0.35)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                color: '#ff334b',
                boxShadow: '0 0 12px rgba(255, 51, 75, 0.25)',
              }}
            >
              <Zap size={16} />
            </div>
            <h3 style={{ fontSize: '0.95rem', fontWeight: 700, color: 'var(--text-primary)' }}>
              Task Flow (Live)
            </h3>
          </div>
          <p style={{ fontSize: '0.78rem', color: 'var(--text-muted)', lineHeight: '1.45', marginBottom: '1.15rem' }}>
            Real-time lifecycle of submitted tasks across the compute mesh.
          </p>
        </div>

        {/* Animated Connected Task Lifecycle Stepper */}
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '0.5rem 0' }}>
          {stages.map((st, i) => {
            const Icon = st.icon
            const isLast = i === stages.length - 1
            const isHighlight = st.id === (hasRunning ? 'execute' : hasPending ? 'queue' : 'submit')

            return (
              <React.Fragment key={st.id}>
                <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '0.45rem' }}>
                  <div
                    style={{
                      width: 36,
                      height: 36,
                      borderRadius: '50%',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      backgroundColor: isHighlight
                        ? 'rgba(255, 51, 75, 0.25)'
                        : st.active
                        ? 'rgba(255, 255, 255, 0.05)'
                        : 'rgba(255, 255, 255, 0.02)',
                      border: isHighlight
                        ? '1.8px solid #ff334b'
                        : st.active
                        ? '1.2px solid rgba(255, 51, 75, 0.45)'
                        : '1px solid var(--border-subtle)',
                      color: isHighlight ? '#ff334b' : st.active ? '#ffa8b4' : 'var(--text-muted)',
                      boxShadow: isHighlight ? '0 0 14px rgba(255, 51, 75, 0.5)' : undefined,
                      transition: 'all 0.2s ease',
                    }}
                  >
                    <Icon size={15} />
                  </div>
                  <span
                    style={{
                      fontSize: '0.7rem',
                      fontWeight: 600,
                      color: isHighlight ? '#ffffff' : 'var(--text-secondary)',
                    }}
                  >
                    {st.label}
                  </span>
                </div>

                {!isLast && (
                  <div style={{ flex: 1, height: 2, display: 'flex', alignItems: 'center', margin: '0 4px', marginBottom: '1.2rem' }}>
                    <svg width="100%" height="4" viewBox="0 0 40 4" preserveAspectRatio="none">
                      <line
                        x1="0"
                        y1="2"
                        x2="40"
                        y2="2"
                        stroke={st.active ? '#ff334b' : 'rgba(255, 255, 255, 0.1)'}
                        strokeWidth="1.8"
                        strokeDasharray={st.active ? '4 3' : undefined}
                      />
                    </svg>
                  </div>
                )}
              </React.Fragment>
            )
          })}
        </div>

        {/* Live Active State Status */}
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', borderTop: '1px solid var(--border-subtle)', paddingTop: '0.75rem', marginTop: '0.5rem' }}>
          <span style={{ fontSize: '0.74rem', color: 'var(--text-muted)' }}>Lifecycle engine</span>
          <span className="mono" style={{ fontSize: '0.72rem', color: 'var(--accent-red)', fontWeight: 600 }}>
            {hasRunning ? 'Dispatching active' : hasPending ? 'Tasks queued' : 'Mesh idle / ready'}
          </span>
        </div>

        <CyberneticMeshWave />
      </div>

      {/* ============================================================== */}
      {/* SECTION C: System Health                                       */}
      {/* ============================================================== */}
      <div
        className="card"
        style={{
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'space-between',
          position: 'relative',
          overflow: 'hidden',
        }}
      >
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem', marginBottom: '0.45rem' }}>
            <div
              style={{
                width: 32,
                height: 32,
                borderRadius: 8,
                backgroundColor: 'rgba(255, 51, 75, 0.15)',
                border: '1px solid rgba(255, 51, 75, 0.35)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                color: '#ff334b',
                boxShadow: '0 0 12px rgba(255, 51, 75, 0.25)',
              }}
            >
              <Activity size={16} />
            </div>
            <h3 style={{ fontSize: '0.95rem', fontWeight: 700, color: 'var(--text-primary)' }}>
              System Health
            </h3>
          </div>
          <p style={{ fontSize: '0.78rem', color: 'var(--text-muted)', lineHeight: '1.45', marginBottom: '0.5rem' }}>
            Cluster stability, node health, and orchestrator status at a glance.
          </p>
        </div>

        {/* Circular Semi-Arc Health Gauge */}
        <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', padding: '0.5rem 0' }}>
          <div style={{ position: 'relative', width: 130, height: 80, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
            <svg width="130" height="80" viewBox="0 0 130 80">
              <defs>
                <filter id="healthGlow" x="-20%" y="-20%" width="140%" height="140%">
                  <feGaussianBlur stdDeviation="3" result="blur" />
                  <feMerge>
                    <feMergeNode in="blur" />
                    <feMergeNode in="SourceGraphic" />
                  </feMerge>
                </filter>
              </defs>

              {/* Background Arc */}
              <path
                d="M 15 70 A 50 50 0 0 1 115 70"
                fill="none"
                stroke="rgba(255, 255, 255, 0.08)"
                strokeWidth="10"
                strokeLinecap="round"
              />
              {/* Emerald Active Arc */}
              <path
                d="M 15 70 A 50 50 0 0 1 115 70"
                fill="none"
                stroke="#10b981"
                strokeWidth="10"
                strokeDasharray={`${(healthNum / 100) * 157.08} 157.08`}
                strokeLinecap="round"
                filter="url(#healthGlow)"
                style={{
                  transition: 'stroke-dasharray 0.4s ease',
                }}
              />
            </svg>

            {/* Centered Score */}
            <div
              style={{
                position: 'absolute',
                bottom: 2,
                left: 0,
                right: 0,
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
                justifyContent: 'center',
              }}
            >
              <span className="mono" style={{ fontSize: '1.45rem', fontWeight: 800, color: '#ffffff', lineHeight: 1 }}>
                {calculatedHealthPct}%
              </span>
              <span style={{ fontSize: '0.68rem', color: 'var(--text-muted)', marginTop: '3px', fontWeight: 600 }}>
                Health Score
              </span>
            </div>
          </div>
        </div>

        {/* Health Detail Breakdown */}
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', borderTop: '1px solid var(--border-subtle)', paddingTop: '0.75rem', marginTop: '0.5rem' }}>
          <span style={{ fontSize: '0.74rem', color: 'var(--text-muted)' }}>Status telemetry</span>
          <span className="badge badge-emerald" style={{ fontSize: '0.7rem' }}>
            {clusterStatus.toUpperCase()}
          </span>
        </div>

        <CyberneticMeshWave />
      </div>
    </div>
  )
}
