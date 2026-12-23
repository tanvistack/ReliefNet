
/* ==========================================
   RELIEFNET - FRONTEND INTERACTIONS
========================================== */

"use strict";

document.addEventListener("DOMContentLoaded", () => {
    initializeWelcomePage();
    initializeSmoothScrolling();
    initializeButtonFeedback();
});

/* Welcome page interactions */
function initializeWelcomePage() {
    const welcomePage = document.querySelector(".welcome-page");

    if (!welcomePage) {
        return;
    }

    // Add a class after the page has loaded.
    welcomePage.classList.add("page-loaded");

    // Update the footer year automatically.
    const footer = document.querySelector(".welcome-footer");

    if (footer) {
        const yearLabel = footer.querySelector(".copyright-year");

        if (yearLabel) {
            yearLabel.textContent = new Date().getFullYear();
        }
    }

    console.log("ReliefNet welcome page initialized.");
}

/* Smooth scrolling for internal page links */
function initializeSmoothScrolling() {
    const internalLinks = document.querySelectorAll('a[href^="#"]');

    internalLinks.forEach((link) => {
        link.addEventListener("click", (event) => {
            const targetId = link.getAttribute("href");

            if (!targetId || targetId === "#") {
                return;
            }

            const targetElement = document.querySelector(targetId);

            if (targetElement) {
                event.preventDefault();

                targetElement.scrollIntoView({
                    behavior: "smooth",
                    block: "start"
                });
            }
        });
    });
}

/* Small interaction feedback for buttons */
function initializeButtonFeedback() {
    const buttons = document.querySelectorAll(
        ".primary-button, .secondary-button"
    );

    buttons.forEach((button) => {
        button.addEventListener("click", () => {
            button.classList.add("button-activated");

            window.setTimeout(() => {
                button.classList.remove("button-activated");
            }, 250);
        });
    });
}


/* ===== LOGIN AND SIGN UP TAB SWITCHING ===== */

document.addEventListener("DOMContentLoaded", () => {
    const loginTab = document.getElementById("loginTab");
    const signupTab = document.getElementById("signupTab");
    const loginForm = document.getElementById("loginForm");
    const signupForm = document.getElementById("signupForm");

    if (!loginTab || !signupTab || !loginForm || !signupForm) {
        return;
    }

    loginTab.addEventListener("click", () => {
        loginForm.hidden = false;
        signupForm.hidden = true;
        loginTab.classList.add("active");
        signupTab.classList.remove("active");
    });

    signupTab.addEventListener("click", () => {
        loginForm.hidden = true;
        signupForm.hidden = false;
        signupTab.classList.add("active");
        loginTab.classList.remove("active");
    });

    loginForm.addEventListener("submit", (event) => {
        event.preventDefault();
        document.getElementById("loginMessage").textContent =
            "Login UI is ready. Backend authentication is not connected yet.";
    });

    signupForm.addEventListener("submit", (event) => {
        event.preventDefault();
        document.getElementById("signupMessage").textContent =
            "Sign-up UI is ready. Account creation is not connected yet.";
    });
});
