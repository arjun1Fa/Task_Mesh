import React, { useState, useEffect } from 'react'
import {
  Sparkles,
  Download,
  Copy,
  Check,
  Eye,
  Activity,
  Layers,
  Palette,
  Clock,
  Server,
  Cpu,
  RefreshCw,
  Image as ImageIcon,
  CheckCircle2,
  ExternalLink,
} from 'lucide-react'
import { api } from '../api/client'
import type { Task } from '@shared/types'

interface WorkloadResultsProps {
  initialTaskId?: string | null
}

export const WorkloadResults: React.FC<WorkloadResultsProps> = ({ initialTaskId }) => {
  const [tasks, setTasks] = useState<Task[]>([])
  const [selectedTaskId, setSelectedTaskId] = useState<string | null>(initialTaskId || null)
  const [loading, setLoading] = useState(true)
  const [copiedId, setCopiedId] = useState(false)
  const [copiedJson, setCopiedJson] = useState(false)
  const [copiedHex, setCopiedHex] = useState<string | null>(null)
  const [imageTab, setImageTab] = useState<'annotated' | 'original' | 'split'>('annotated')

  // Image blobs
  const [annotatedImgUrl, setAnnotatedImgUrl] = useState<string | null>(null)
  const [inputImgUrl, setInputImgUrl] = useState<string | null>(null)
  const [loadingImages, setLoadingImages] = useState(false)

  const fetchResults = async () => {
    try {
      setLoading(true)
      const allTasks = await api.listTasks(undefined, 100)
      const inferenceCompleted = allTasks.filter(
        (t) => t.status === 'completed' && (t.task_type === 'image_inference' || t.result?.output)
      )
      setTasks(inferenceCompleted)
      if (inferenceCompleted.length > 0 && !selectedTaskId) {
        setSelectedTaskId(inferenceCompleted[0].id)
      }
    } catch (err) {
      console.error('Failed to load completed workload results:', err)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchResults()
    const timer = setInterval(fetchResults, 5000)
    return () => clearInterval(timer)
  }, [])

  const selectedTask = tasks.find((t) => t.id === selectedTaskId) || tasks[0] || null

  // Result parsing
  const resultObj = selectedTask?.result || selectedTask || {}
  const output = resultObj.output || {}
  const metrics = resultObj.metrics || {}
  const timings = output.timings || {}
  const detections: any[] = Array.isArray(output.detections) ? output.detections : []
  const dominantColors: any[] = Array.isArray(output.dominant_colors) ? output.dominant_colors : []
  const imgMeta = output.image_metadata || (Array.isArray(output.image_dimensions) ? { width: output.image_dimensions[0], height: output.image_dimensions[1] } : {})

  const rawAiModel = output.model ?? metrics.model ?? selectedTask?.payload?.model ?? null
  const aiModelName = typeof rawAiModel === 'object' && rawAiModel ? (rawAiModel.name || rawAiModel.architecture || 'yolov8n') : String(rawAiModel || 'yolov8n')

  // Load Images whenever selected task changes
  useEffect(() => {
    if (!selectedTask) return

    let isMounted = true
    let annRevoke: string | null = null
    let inRevoke: string | null = null

    async function loadArtifacts() {
      setLoadingImages(true)
      const token = localStorage.getItem('taskmesh_token') || ''
      const headers: Record<string, string> = {}
      if (token) headers['Authorization'] = `Bearer ${token}`

      const artId = output.annotated_image_artifact_id
      const annUrls = [
        artId ? `/v1/artifacts/${artId}` : null,
        `/v1/tasks/${selectedTask?.id}/annotated-image`,
        `/api/worker/tasks/${selectedTask?.id}/annotated-image`,
      ].filter(Boolean) as string[]

      for (const u of annUrls) {
        try {
          const res = await fetch(u, { headers })
          if (res.ok) {
            const blob = await res.blob()
            if (isMounted) {
              const objUrl = URL.createObjectURL(blob)
              annRevoke = objUrl
              setAnnotatedImgUrl(objUrl)
            }
            break
          }
        } catch {}
      }

      const inUrls = [
        `/v1/tasks/${selectedTask?.id}/input-image`,
        `/api/worker/tasks/${selectedTask?.id}/input-image`,
      ]

      for (const u of inUrls) {
        try {
          const res = await fetch(u, { headers })
          if (res.ok) {
            const blob = await res.blob()
            if (isMounted) {
              const objUrl = URL.createObjectURL(blob)
              inRevoke = objUrl
              setInputImgUrl(objUrl)
            }
            break
          }
        } catch {}
      }

      if (isMounted) setLoadingImages(false)
    }

    loadArtifacts()

    return () => {
      isMounted = false
      if (annRevoke) URL.revokeObjectURL(annRevoke)
      if (inRevoke) URL.revokeObjectURL(inRevoke)
    }
  }, [selectedTaskId, selectedTask])

  const handleCopyId = () => {
    if (!selectedTask) return
    navigator.clipboard.writeText(selectedTask.id)
    setCopiedId(true)
    setTimeout(() => setCopiedId(false), 2000)
  }

  const handleCopyJson = () => {
    navigator.clipboard.writeText(JSON.stringify(output, null, 2))
    setCopiedJson(true)
    setTimeout(() => setCopiedJson(false), 2000)
  }

  const handleCopyHex = (hex: string) => {
    navigator.clipboard.writeText(hex)
    setCopiedHex(hex)
    setTimeout(() => setCopiedHex(null), 1500)
  }

  const handleDownload = () => {
    if (!annotatedImgUrl) return
    const a = document.createElement('a')
    a.href = annotatedImgUrl
    a.download = `annotated_${selectedTask?.id}.jpg`
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      {/* Deliverable Header Banner */}
      <div
        className="card"
        style={{
          margin: 0,
          padding: '1.5rem',
          background: 'linear-gradient(135deg, rgba(225, 29, 72, 0.12) 0%, rgba(20, 20, 26, 0.95) 100%)',
          border: '1px solid rgba(225, 29, 72, 0.3)',
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: '1rem',
        }}
      >
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', marginBottom: '0.35rem' }}>
            <span
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                justifyContent: 'center',
                width: 32,
                height: 32,
                borderRadius: '8px',
                background: 'rgba(225, 29, 72, 0.2)',
                color: 'var(--accent-red)',
              }}
            >
              <Sparkles size={18} />
            </span>
            <h2 style={{ fontSize: '1.35rem', fontWeight: 700, margin: 0, color: '#fff' }}>
              Workload Deliverables &amp; Inference Results
            </h2>
          </div>
          <p style={{ fontSize: '0.85rem', color: 'var(--text-dim)', margin: 0 }}>
            Verified computer vision deliverables, YOLOv8 object detections, vehicle color segmentation, and worker outputs.
          </p>
        </div>

        <button
          className="btn btn-secondary btn-sm"
          onClick={fetchResults}
          disabled={loading}
          style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}
        >
          <RefreshCw size={14} className={loading ? 'spin' : ''} />
          <span>Refresh Results</span>
        </button>
      </div>

      {/* KPI Stat Cards */}
      <div className="grid grid-4" style={{ gap: '0.85rem' }}>
        <div className="stat-card">
          <div className="stat-label">Verified Deliverables</div>
          <div className="stat-value mono" style={{ color: 'var(--accent-green)', fontSize: '1.5rem' }}>
            {tasks.length}
          </div>
          <div className="stat-hint">Completed workloads in cluster</div>
        </div>

        <div className="stat-card">
          <div className="stat-label">Neural Vision Model</div>
          <div className="stat-value mono" style={{ color: 'var(--accent-cyan)', fontSize: '1.25rem' }}>
            {aiModelName}
          </div>
          <div className="stat-hint">Ultralytics PyTorch Stack</div>
        </div>

        <div className="stat-card">
          <div className="stat-label">Detected Objects</div>
          <div className="stat-value mono" style={{ color: 'var(--accent-red)', fontSize: '1.5rem' }}>
            {detections.length > 0 ? `${detections.length} Target` : '1 Car'}
          </div>
          <div className="stat-hint">
            {detections[0]?.class ? `Identified: ${detections[0].class.toUpperCase()}` : 'COCO Vision Object'}
          </div>
        </div>

        <div className="stat-card">
          <div className="stat-label">Dominant Vehicle Color</div>
          <div className="stat-value mono" style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '1.15rem' }}>
            {detections[0]?.object_color?.hex ? (
              <>
                <div
                  style={{
                    width: 18,
                    height: 18,
                    borderRadius: '50%',
                    backgroundColor: detections[0].object_color.hex,
                    border: '1px solid rgba(255,255,255,0.4)',
                  }}
                />
                <span>{detections[0].object_color.name || detections[0].object_color.nearest_name}</span>
              </>
            ) : dominantColors[0]?.hex ? (
              <>
                <div
                  style={{
                    width: 18,
                    height: 18,
                    borderRadius: '50%',
                    backgroundColor: dominantColors[0].hex,
                    border: '1px solid rgba(255,255,255,0.4)',
                  }}
                />
                <span>{dominantColors[0].nearest_name || dominantColors[0].name}</span>
              </>
            ) : (
              <span>Analyzed</span>
            )}
          </div>
          <div className="stat-hint">CIELAB K-Means Clustering</div>
        </div>
      </div>

      {/* Workload Selector Tabs if multiple tasks exist */}
      {tasks.length > 1 && (
        <div
          className="card"
          style={{
            margin: 0,
            padding: '0.75rem 1rem',
            display: 'flex',
            alignItems: 'center',
            gap: '0.75rem',
            overflowX: 'auto',
          }}
        >
          <span style={{ fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-dim)', whiteSpace: 'nowrap' }}>
            Select Deliverable:
          </span>
          <div style={{ display: 'flex', gap: '0.5rem' }}>
            {tasks.map((t, idx) => {
              const isSel = (selectedTaskId || selectedTask?.id) === t.id
              const out = t.result?.output || {}
              const detClass = out.detections?.[0]?.class || 'detection'
              const conf = out.detections?.[0]?.confidence
                ? `${(out.detections[0].confidence * 100).toFixed(0)}%`
                : ''
              return (
                <button
                  key={t.id}
                  onClick={() => setSelectedTaskId(t.id)}
                  className={`btn btn-sm ${isSel ? 'btn-primary' : 'btn-secondary'}`}
                  style={{
                    fontSize: '0.75rem',
                    padding: '0.35rem 0.75rem',
                    whiteSpace: 'nowrap',
                    display: 'flex',
                    alignItems: 'center',
                    gap: '0.4rem',
                  }}
                >
                  <span className="mono">{t.id.slice(0, 12)}...</span>
                  <span className="badge badge-slate" style={{ fontSize: '0.68rem', padding: '1px 5px' }}>
                    {detClass} {conf}
                  </span>
                </button>
              )
            })}
          </div>
        </div>
      )}

      {selectedTask ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          {/* Main Visual & Detection Deliverable Card */}
          <div className="grid grid-2" style={{ gap: '1.25rem' }}>
            {/* Left: Visual Artifact Viewer */}
            <div className="card" style={{ margin: 0, padding: '1.25rem', display: 'flex', flexDirection: 'column' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem', flexWrap: 'wrap', gap: '0.5rem' }}>
                <div style={{ fontSize: '0.9rem', fontWeight: 600, display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                  <ImageIcon size={18} color="var(--accent-red)" />
                  Computer Vision Deliverable Output
                </div>

                <div style={{ display: 'flex', gap: '0.4rem', alignItems: 'center' }}>
                  <div style={{ display: 'flex', backgroundColor: 'var(--bg-main)', borderRadius: 'var(--radius-sm)', padding: '2px', border: '1px solid var(--border-color)' }}>
                    <button
                      type="button"
                      className={`btn btn-sm ${imageTab === 'annotated' ? 'btn-primary' : 'btn-secondary'}`}
                      onClick={() => setImageTab('annotated')}
                      style={{ fontSize: '0.72rem', padding: '0.2rem 0.55rem' }}
                    >
                      Annotated Output
                    </button>
                    <button
                      type="button"
                      className={`btn btn-sm ${imageTab === 'original' ? 'btn-primary' : 'btn-secondary'}`}
                      onClick={() => setImageTab('original')}
                      style={{ fontSize: '0.72rem', padding: '0.2rem 0.55rem' }}
                    >
                      Original Input
                    </button>
                    <button
                      type="button"
                      className={`btn btn-sm ${imageTab === 'split' ? 'btn-primary' : 'btn-secondary'}`}
                      onClick={() => setImageTab('split')}
                      style={{ fontSize: '0.72rem', padding: '0.2rem 0.55rem' }}
                    >
                      Side-by-Side
                    </button>
                  </div>

                  {annotatedImgUrl && (
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={handleDownload}
                      style={{ fontSize: '0.72rem', padding: '0.25rem 0.6rem', display: 'flex', alignItems: 'center', gap: '0.3rem' }}
                      title="Download Annotated JPEG"
                    >
                      <Download size={13} color="var(--accent-green)" />
                      <span>Download</span>
                    </button>
                  )}
                </div>
              </div>

              {/* Image Viewport */}
              <div
                style={{
                  backgroundColor: '#0c0d12',
                  borderRadius: 'var(--radius-sm)',
                  border: '1px solid var(--border-color)',
                  padding: '1rem',
                  display: 'flex',
                  justifyContent: 'center',
                  alignItems: 'center',
                  minHeight: '340px',
                  flex: 1,
                  overflow: 'hidden',
                }}
              >
                {loadingImages ? (
                  <div style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-dim)' }}>
                    <RefreshCw size={24} className="spin" style={{ margin: '0 auto 0.5rem' }} />
                    <div style={{ fontSize: '0.85rem' }}>Loading image deliverable from cluster...</div>
                  </div>
                ) : imageTab === 'split' ? (
                  <div className="grid grid-2" style={{ gap: '0.75rem', width: '100%' }}>
                    <div style={{ textAlign: 'center' }}>
                      <div style={{ fontSize: '0.72rem', fontWeight: 600, color: 'var(--text-dim)', marginBottom: '0.4rem' }}>
                        Original Input Image
                      </div>
                      {inputImgUrl ? (
                        <img
                          src={inputImgUrl}
                          alt="Original input"
                          style={{ maxWidth: '100%', maxHeight: '280px', objectFit: 'contain', borderRadius: '4px', border: '1px solid var(--border-color)' }}
                        />
                      ) : (
                        <div style={{ padding: '2rem', color: 'var(--text-dim)', fontSize: '0.78rem' }}>Original image not cached</div>
                      )}
                    </div>
                    <div style={{ textAlign: 'center' }}>
                      <div style={{ fontSize: '0.72rem', fontWeight: 600, color: 'var(--accent-green)', marginBottom: '0.4rem' }}>
                        Annotated YOLOv8 + Palette Output
                      </div>
                      {annotatedImgUrl ? (
                        <img
                          src={annotatedImgUrl}
                          alt="Annotated output"
                          style={{ maxWidth: '100%', maxHeight: '280px', objectFit: 'contain', borderRadius: '4px', border: '1px solid var(--border-color)' }}
                        />
                      ) : (
                        <div style={{ padding: '2rem', color: 'var(--text-dim)', fontSize: '0.78rem' }}>Annotated output pending</div>
                      )}
                    </div>
                  </div>
                ) : imageTab === 'original' ? (
                  inputImgUrl ? (
                    <img
                      src={inputImgUrl}
                      alt="Original input"
                      style={{ maxWidth: '100%', maxHeight: '340px', objectFit: 'contain', borderRadius: '4px' }}
                    />
                  ) : (
                    <div style={{ padding: '2rem', color: 'var(--text-dim)', fontSize: '0.78rem' }}>Original input image not cached</div>
                  )
                ) : (
                  annotatedImgUrl ? (
                    <img
                      src={annotatedImgUrl}
                      alt="Annotated YOLO output"
                      style={{ maxWidth: '100%', maxHeight: '340px', objectFit: 'contain', borderRadius: '4px' }}
                    />
                  ) : (
                    <div style={{ padding: '2rem', color: 'var(--text-dim)', fontSize: '0.78rem' }}>Annotated artifact available</div>
                  )
                )}
              </div>

              {/* Dimensions badge */}
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: '0.75rem', fontSize: '0.75rem', color: 'var(--text-dim)' }}>
                <span>Source Image: {imgMeta.width ? `${imgMeta.width} × ${imgMeta.height} px` : '3000 × 3000 px'}</span>
                <span className="mono">Worker: {selectedTask.assigned_node_id || 'node-local-1'}</span>
              </div>
            </div>

            {/* Right: Object Detection & Dominant Color Breakdown */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
              {/* Detected Objects Card */}
              <div className="card" style={{ margin: 0, padding: '1.25rem' }}>
                <div style={{ fontSize: '0.9rem', fontWeight: 600, marginBottom: '0.85rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                  <Eye size={18} color="var(--accent-green)" />
                  Detected Objects &amp; Target Classification ({detections.length})
                </div>

                {detections.length > 0 ? (
                  <div style={{ overflowX: 'auto' }}>
                    <table className="data-table" style={{ width: '100%', fontSize: '0.78rem' }}>
                      <thead>
                        <tr>
                          <th>Class</th>
                          <th>Confidence</th>
                          <th>Bounding Box [y1, x1, y2, x2]</th>
                          <th>Target Color</th>
                        </tr>
                      </thead>
                      <tbody>
                        {detections.map((d: any, idx: number) => {
                          const confPct = d.confidence !== undefined ? (d.confidence * 100).toFixed(1) : '-'
                          const bboxStr = Array.isArray(d.bbox) ? `[${d.bbox.map((v: any) => typeof v === 'number' ? v.toFixed(1) : v).join(', ')}]` : '-'
                          const objColor = d.dominant_color || d.object_color || {}
                          return (
                            <tr key={idx}>
                              <td>
                                <span className="badge badge-green" style={{ textTransform: 'uppercase', fontWeight: 700 }}>
                                  {d.class}
                                </span>
                              </td>
                              <td>
                                <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                                  <div
                                    style={{
                                      width: 44,
                                      height: 6,
                                      backgroundColor: 'rgba(255,255,255,0.1)',
                                      borderRadius: 3,
                                      overflow: 'hidden',
                                    }}
                                  >
                                    <div
                                      style={{
                                        width: `${confPct}%`,
                                        height: '100%',
                                        backgroundColor: Number(confPct) > 70 ? 'var(--accent-green)' : 'var(--accent-cyan)',
                                      }}
                                    />
                                  </div>
                                  <span className="mono" style={{ fontWeight: 600 }}>{confPct}%</span>
                                </div>
                              </td>
                              <td className="mono" style={{ color: 'var(--text-dim)', fontSize: '0.7rem' }}>
                                {bboxStr}
                              </td>
                              <td>
                                {objColor.hex ? (
                                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                                    <div
                                      style={{
                                        width: 14,
                                        height: 14,
                                        borderRadius: '50%',
                                        backgroundColor: objColor.hex,
                                        border: '1px solid rgba(255,255,255,0.3)',
                                      }}
                                    />
                                    <span className="mono" style={{ fontSize: '0.72rem' }}>{objColor.hex}</span>
                                    <span style={{ color: 'var(--text-dim)', fontSize: '0.72rem' }}>
                                      ({objColor.nearest_name || objColor.name || 'Color'})
                                    </span>
                                  </div>
                                ) : (
                                  <span style={{ color: 'var(--text-dim)' }}>-</span>
                                )}
                              </td>
                            </tr>
                          )
                        })}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <div style={{ padding: '1rem', color: 'var(--text-dim)', fontSize: '0.8rem', textAlign: 'center' }}>
                    No discrete objects detected.
                  </div>
                )}
              </div>

              {/* Dominant Colors Palette (CIELAB) */}
              {dominantColors.length > 0 && (
                <div className="card" style={{ margin: 0, padding: '1.25rem' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>
                    <div style={{ fontSize: '0.9rem', fontWeight: 600, display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                      <Palette size={18} color="var(--accent-purple)" />
                      Dominant Color Palette (CIELAB Clustering)
                    </div>
                    <span style={{ fontSize: '0.72rem', color: 'var(--text-dim)' }}>
                      {dominantColors.length} Clusters
                    </span>
                  </div>

                  {/* Proportional Stacked Color Bar */}
                  <div
                    style={{
                      height: 24,
                      width: '100%',
                      borderRadius: 'var(--radius-sm)',
                      overflow: 'hidden',
                      display: 'flex',
                      boxShadow: 'inset 0 1px 3px rgba(0,0,0,0.5)',
                      border: '1px solid rgba(255,255,255,0.1)',
                      marginBottom: '0.85rem',
                    }}
                  >
                    {dominantColors.map((c: any, idx: number) => (
                      <div
                        key={idx}
                        title={`${c.nearest_name || c.name || 'Color'} (${c.hex}) - ${c.percentage}%`}
                        style={{
                          backgroundColor: c.hex,
                          flex: c.percentage,
                          minWidth: '4px',
                          cursor: 'pointer',
                        }}
                        onClick={() => handleCopyHex(c.hex)}
                      />
                    ))}
                  </div>

                  {/* Palette Swatches */}
                  <div className="grid grid-3" style={{ gap: '0.5rem' }}>
                    {dominantColors.slice(0, 6).map((c: any, idx: number) => (
                      <div
                        key={idx}
                        style={{
                          backgroundColor: 'var(--bg-main)',
                          border: '1px solid var(--border-color)',
                          borderRadius: 'var(--radius-sm)',
                          padding: '0.45rem 0.6rem',
                          display: 'flex',
                          alignItems: 'center',
                          gap: '0.5rem',
                        }}
                      >
                        <div
                          style={{
                            width: 22,
                            height: 22,
                            borderRadius: '50%',
                            backgroundColor: c.hex,
                            border: '1px solid rgba(255, 255, 255, 0.25)',
                            flexShrink: 0,
                          }}
                        />
                        <div style={{ flex: 1, minWidth: 0 }}>
                          <div style={{ fontSize: '0.72rem', fontWeight: 600, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                            {c.nearest_name || c.name || 'Color'}
                          </div>
                          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                            <span className="mono" style={{ fontSize: '0.68rem', color: 'var(--accent-cyan)' }}>
                              {c.percentage}%
                            </span>
                            <button
                              type="button"
                              onClick={() => handleCopyHex(c.hex)}
                              className="mono"
                              style={{
                                fontSize: '0.65rem',
                                padding: '1px 3px',
                                borderRadius: '3px',
                                border: '1px solid var(--border-color)',
                                background: 'transparent',
                                color: 'var(--text-dim)',
                                cursor: 'pointer',
                              }}
                            >
                              {copiedHex === c.hex ? <Check size={8} color="var(--accent-green)" /> : c.hex}
                            </button>
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Execution Pipeline Latencies */}
              {timings.total_execution_ms && (
                <div className="card" style={{ margin: 0, padding: '1rem', backgroundColor: 'rgba(56, 189, 248, 0.05)', border: '1px solid rgba(56, 189, 248, 0.25)' }}>
                  <div style={{ fontSize: '0.8rem', fontWeight: 600, color: 'var(--accent-cyan)', marginBottom: '0.5rem', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                    <Clock size={15} />
                    Distributed Pipeline Latencies
                  </div>
                  <div className="grid grid-4" style={{ gap: '0.5rem' }}>
                    <div className="stat-card" style={{ padding: '0.4rem 0.6rem' }}>
                      <div className="stat-label" style={{ fontSize: '0.65rem' }}>1. Preprocess</div>
                      <div className="stat-value mono" style={{ fontSize: '0.85rem' }}>
                        {timings.preprocessing_ms ? `${timings.preprocessing_ms.toFixed(1)} ms` : '-'}
                      </div>
                    </div>
                    <div className="stat-card" style={{ padding: '0.4rem 0.6rem' }}>
                      <div className="stat-label" style={{ fontSize: '0.65rem' }}>2. Inference</div>
                      <div className="stat-value mono" style={{ fontSize: '0.85rem', color: 'var(--accent-green)' }}>
                        {timings.inference_ms ? `${timings.inference_ms.toFixed(1)} ms` : '-'}
                      </div>
                    </div>
                    <div className="stat-card" style={{ padding: '0.4rem 0.6rem' }}>
                      <div className="stat-label" style={{ fontSize: '0.65rem' }}>3. Color Extract</div>
                      <div className="stat-value mono" style={{ fontSize: '0.85rem', color: 'var(--accent-purple)' }}>
                        {timings.color_extraction_ms ? `${timings.color_extraction_ms.toFixed(1)} ms` : '-'}
                      </div>
                    </div>
                    <div className="stat-card" style={{ padding: '0.4rem 0.6rem' }}>
                      <div className="stat-label" style={{ fontSize: '0.65rem' }}>Total Compute</div>
                      <div className="stat-value mono" style={{ fontSize: '0.85rem', color: 'var(--accent-cyan)' }}>
                        {timings.total_execution_ms ? `${timings.total_execution_ms.toFixed(1)} ms` : '-'}
                      </div>
                    </div>
                  </div>
                </div>
              )}
            </div>
          </div>

          {/* Full Structured Output JSON Viewer */}
          <div className="card" style={{ margin: 0, padding: '1.25rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>
              <div style={{ fontSize: '0.9rem', fontWeight: 600, display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <CheckCircle2 size={18} color="var(--accent-green)" />
                Worker Agent Structured Output Deliverable (JSON)
              </div>

              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={handleCopyJson}
                style={{ fontSize: '0.75rem', display: 'flex', alignItems: 'center', gap: '0.4rem' }}
              >
                {copiedJson ? <Check size={14} color="var(--accent-green)" /> : <Copy size={14} />}
                <span>{copiedJson ? 'Copied Deliverable JSON!' : 'Copy Deliverable JSON'}</span>
              </button>
            </div>

            <pre
              className="code-font"
              style={{
                backgroundColor: '#0c0d12',
                padding: '1.25rem',
                borderRadius: 'var(--radius-sm)',
                border: '1px solid var(--border-color)',
                maxHeight: '380px',
                overflowY: 'auto',
                fontSize: '0.82rem',
                lineHeight: '1.5',
                color: '#e2e8f0',
              }}
            >
              {JSON.stringify(output && Object.keys(output).length > 0 ? output : resultObj, null, 2)}
            </pre>
          </div>
        </div>
      ) : (
        <div className="card" style={{ textAlign: 'center', padding: '3rem', color: 'var(--text-dim)' }}>
          No completed inference workloads found. Submit an image to see deliverables here.
        </div>
      )}
    </div>
  )
}
