// Firebase configuration provided by the user
const firebaseConfig = {
    apiKey: "AIzaSyBPie2C5rfk6vb6_3rObPWfTPE0jRXH3Fg",
    authDomain: "deal-hunt-0e8jp3.firebaseapp.com",
    projectId: "deal-hunt-0e8jp3",
    storageBucket: "deal-hunt-0e8jp3.firebasestorage.app",
    messagingSenderId: "166915251547",
    appId: "1:166915251547:web:7df01f8c9f74c876724e7e"
};

// Initialize Firebase
import { initializeApp } from "https://www.gstatic.com/firebasejs/10.8.0/firebase-app.js";
import {
    getAuth,
    GoogleAuthProvider,
    signInWithPopup,
    signInWithEmailAndPassword,
    createUserWithEmailAndPassword,
    updateProfile,
    signOut,
    onAuthStateChanged
} from "https://www.gstatic.com/firebasejs/10.8.0/firebase-auth.js";
import { getFirestore } from "https://www.gstatic.com/firebasejs/10.8.0/firebase-firestore.js";

const app = initializeApp(firebaseConfig);
const auth = getAuth(app);
const db = getFirestore(app);
const provider = new GoogleAuthProvider();

export {
    auth,
    db,
    provider,
    signInWithPopup,
    signInWithEmailAndPassword,
    createUserWithEmailAndPassword,
    updateProfile,
    signOut,
    onAuthStateChanged
};
