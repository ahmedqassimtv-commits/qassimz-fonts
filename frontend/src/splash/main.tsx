import React from "react";
import { createRoot } from "react-dom/client";
import SplashApp from "./SplashApp";
import "./splash.css";

const container = document.getElementById("splash-root");
if (!container) throw new Error("splash root missing");

createRoot(container).render(
  <React.StrictMode>
    <SplashApp />
  </React.StrictMode>,
);
