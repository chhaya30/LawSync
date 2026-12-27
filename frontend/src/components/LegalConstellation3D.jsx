import { useEffect, useRef } from 'react'
import * as THREE from 'three'

/**
 * Lightweight, theme-matched 3D legal knowledge constellation.
 * Respects prefers-reduced-motion, caps DPR, pauses when tab is hidden, and cleans up on unmount.
 */
export default function LegalConstellation3D({ className = '', intensity = 1 }) {
  const hostRef = useRef(null)

  useEffect(() => {
    const host = hostRef.current
    if (!host) return
    const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches

    let renderer
    try {
      renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true, powerPreference: 'low-power' })
    } catch {
      return
    }

    const dpr = Math.min(window.devicePixelRatio || 1, 1.5)
    renderer.setPixelRatio(dpr)
    renderer.setClearColor(0x000000, 0)
    host.appendChild(renderer.domElement)

    const scene = new THREE.Scene()
    const camera = new THREE.PerspectiveCamera(46, 1, 0.1, 100)
    camera.position.z = 9.5

    const group = new THREE.Group()
    scene.add(group)

    // Soft architectural wireframe icosahedron (outer sync halo)
    const outerGeo = new THREE.IcosahedronGeometry(3.4, 1)
    const outerWire = new THREE.WireframeGeometry(outerGeo)
    const outerMat = new THREE.LineBasicMaterial({
      color: 0x8b7ff5,
      transparent: true,
      opacity: 0.14 * intensity,
    })
    const outerMesh = new THREE.LineSegments(outerWire, outerMat)
    group.add(outerMesh)

    // Inner precision ring (scales of law / synchronized axis)
    const ringGeo = new THREE.TorusGeometry(2.35, 0.012, 8, 96)
    const ringMat = new THREE.MeshBasicMaterial({
      color: 0xd9b97a,
      transparent: true,
      opacity: 0.28 * intensity,
    })
    const ring1 = new THREE.Mesh(ringGeo, ringMat)
    ring1.rotation.x = Math.PI * 0.36
    ring1.rotation.y = Math.PI * 0.15
    group.add(ring1)

    const ring2Geo = new THREE.TorusGeometry(1.75, 0.01, 8, 72)
    const ring2Mat = new THREE.MeshBasicMaterial({
      color: 0x67d3c1,
      transparent: true,
      opacity: 0.22 * intensity,
    })
    const ring2 = new THREE.Mesh(ring2Geo, ring2Mat)
    ring2.rotation.x = -Math.PI * 0.28
    ring2.rotation.z = Math.PI * 0.22
    group.add(ring2)

    // Citation node constellation
    const nodeCount = 46
    const positions = new Float32Array(nodeCount * 3)
    const nodes = []
    for (let i = 0; i < nodeCount; i++) {
      const phi = Math.acos(1 - (2 * (i + 0.5)) / nodeCount)
      const theta = Math.PI * (1 + Math.sqrt(5)) * i
      const r = 1.6 + (i % 5) * 0.52
      const x = r * Math.sin(phi) * Math.cos(theta)
      const y = r * Math.sin(phi) * Math.sin(theta)
      const z = r * Math.cos(phi)
      positions[i * 3] = x
      positions[i * 3 + 1] = y
      positions[i * 3 + 2] = z
      nodes.push(new THREE.Vector3(x, y, z))
    }

    const ptsGeo = new THREE.BufferGeometry()
    ptsGeo.setAttribute('position', new THREE.BufferAttribute(positions, 3))
    const ptsMat = new THREE.PointsMaterial({
      color: 0xc2b9ff,
      size: 0.095,
      transparent: true,
      opacity: 0.72 * intensity,
    })
    const points = new THREE.Points(ptsGeo, ptsMat)
    group.add(points)

    // Subtle edges connecting close nodes (precedent graph)
    const lineVerts = []
    for (let i = 0; i < nodes.length; i++) {
      for (let j = i + 1; j < nodes.length; j++) {
        if (nodes[i].distanceTo(nodes[j]) < 1.55) {
          lineVerts.push(nodes[i].x, nodes[i].y, nodes[i].z, nodes[j].x, nodes[j].y, nodes[j].z)
        }
      }
    }
    const edgeGeo = new THREE.BufferGeometry()
    edgeGeo.setAttribute('position', new THREE.Float32BufferAttribute(lineVerts, 3))
    const edgeMat = new THREE.LineBasicMaterial({
      color: 0x8a7cf4,
      transparent: true,
      opacity: 0.16 * intensity,
    })
    group.add(new THREE.LineSegments(edgeGeo, edgeMat))

    const resize = () => {
      const width = host.clientWidth || window.innerWidth
      const height = host.clientHeight || window.innerHeight
      renderer.setSize(width, height, false)
      camera.aspect = width / Math.max(1, height)
      camera.updateProjectionMatrix()
    }
    resize()
    window.addEventListener('resize', resize)

    let targetX = 0
    let targetY = 0
    const onMove = (e) => {
      targetX = (e.clientX / window.innerWidth - 0.5) * 0.35
      targetY = (e.clientY / window.innerHeight - 0.5) * 0.25
    }
    if (!reduced) window.addEventListener('pointermove', onMove, { passive: true })

    let rafId = 0
    let lastTime = performance.now()
    const animate = (now) => {
      if (document.hidden) {
        rafId = requestAnimationFrame(animate)
        return
      }
      const dt = Math.min(0.05, (now - lastTime) / 1000)
      lastTime = now
      if (!reduced) {
        group.rotation.y += dt * 0.085
        group.rotation.x += (targetY - group.rotation.x) * 0.03
        group.rotation.z += (targetX * 0.4 - group.rotation.z) * 0.03
        ring1.rotation.z += dt * 0.06
        ring2.rotation.y -= dt * 0.05
      }
      renderer.render(scene, camera)
      if (!reduced) rafId = requestAnimationFrame(animate)
    }
    animate(lastTime)

    return () => {
      if (rafId) cancelAnimationFrame(rafId)
      window.removeEventListener('resize', resize)
      window.removeEventListener('pointermove', onMove)
      outerGeo.dispose()
      outerWire.dispose()
      outerMat.dispose()
      ringGeo.dispose()
      ringMat.dispose()
      ring2Geo.dispose()
      ring2Mat.dispose()
      ptsGeo.dispose()
      ptsMat.dispose()
      edgeGeo.dispose()
      edgeMat.dispose()
      renderer.dispose()
      if (renderer.domElement.parentNode === host) host.removeChild(renderer.domElement)
    }
  }, [intensity])

  return <div ref={hostRef} className={`three-constellation ${className}`} aria-hidden="true" />
}
