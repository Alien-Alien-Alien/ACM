import React, { useRef, useEffect } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls';

const OrbitalVisualizer = ({ data }) => {
  const mountRef = useRef(null);
  const sceneRef = useRef(null);
  const debrisMeshRef = useRef(null);

  // 1. Initial Scene Setup (Runs ONCE)
  useEffect(() => {
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x020205);
    const camera = new THREE.PerspectiveCamera(75, window.innerWidth / window.innerHeight, 0.1, 1000);
    const renderer = new THREE.WebGLRenderer({ antialias: true });
    
    renderer.setSize(mountRef.current.clientWidth, mountRef.current.clientHeight);
    mountRef.current.appendChild(renderer.domElement);

    // Earth (Radius ~6.378 units)
    const earthGeo = new THREE.SphereGeometry(6.378, 64, 64);
    const earthMat = new THREE.MeshPhongMaterial({ 
      color: 0x156289, 
      emissive: 0x072534, 
      side: THREE.DoubleSide, 
      flatShading: false,
      wireframe: true 
    });
    const earth = new THREE.Mesh(earthGeo, earthMat);
    scene.add(earth);

    // Debris Cloud setup
    const debrisGeo = new THREE.BoxGeometry(0.02, 0.02, 0.02);
    const debrisMat = new THREE.MeshBasicMaterial({ color: 0x00ff00 });
    const debrisMesh = new THREE.InstancedMesh(debrisGeo, debrisMat, 20000);
    scene.add(debrisMesh);

    // Lighting
    const ambientLight = new THREE.AmbientLight(0x404040, 2);
    scene.add(ambientLight);
    const sunLight = new THREE.DirectionalLight(0xffffff, 2);
    sunLight.position.set(5, 3, 5);
    scene.add(sunLight);

    camera.position.set(12, 12, 12);
    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;

    sceneRef.current = scene;
    debrisMeshRef.current = debrisMesh;

    const animate = () => {
      requestAnimationFrame(animate);
      controls.update();
      renderer.render(scene, camera);
    };
    animate();

    // Handle Window Resize
    const handleResize = () => {
      camera.aspect = mountRef.current.clientWidth / mountRef.current.clientHeight;
      camera.updateProjectionMatrix();
      renderer.setSize(mountRef.current.clientWidth, mountRef.current.clientHeight);
    };
    window.addEventListener('resize', handleResize);

    return () => {
      window.removeEventListener('resize', handleResize);
      renderer.dispose();
      mountRef.current?.removeChild(renderer.domElement);
    };
  }, []);

  // 2. Data Update (Runs when data changes)
  useEffect(() => {
    if (data?.debris_cloud && debrisMeshRef.current) {
      const dummy = new THREE.Object3D();
      data.debris_cloud.forEach((d, i) => {
        // AXIS SWAP: ECI(x, y, z) -> ThreeJS(x, z, -y) 
        // This puts the North Pole (Z) on the Y-axis (Up)
        dummy.position.set(d[1] / 1000, d[3] / 1000, -d[2] / 1000);
        dummy.updateMatrix();
        debrisMeshRef.current.setMatrixAt(i, dummy.matrix);
      });
      debrisMeshRef.current.instanceMatrix.needsUpdate = true;
    }
  }, [data]);

  return <div ref={mountRef} style={{ width: '100%', height: '100%' }} />;
};

export default OrbitalVisualizer;