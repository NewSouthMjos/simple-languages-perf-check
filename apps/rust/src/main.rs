use axum::{
    extract::{rejection::JsonRejection, State},
    http::StatusCode,
    response::IntoResponse,
    routing::{get, post},
    Json, Router,
};
use serde::Deserialize;
use sqlx::postgres::{PgConnectOptions, PgPoolOptions, PgSslMode};
use sqlx::PgPool;
use std::net::SocketAddr;
use std::str::FromStr;
use std::time::Duration;
use validator::Validate;

#[derive(Deserialize, Validate)]
struct CreateGood {
    #[validate(length(min = 1, max = 100))]
    title: String,
    #[validate(length(max = 500))]
    description: String,
    #[validate(range(min = 1))]
    price: i32,
}

async fn health() -> impl IntoResponse {
    (StatusCode::OK, "OK")
}

async fn create_good(
    State(pool): State<PgPool>,
    body: Result<Json<CreateGood>, JsonRejection>,
) -> impl IntoResponse {
    let Json(payload) = match body {
        Ok(json) => json,
        Err(_) => return StatusCode::BAD_REQUEST.into_response(),
    };

    if payload.validate().is_err() {
        return StatusCode::BAD_REQUEST.into_response();
    }

    let result = sqlx::query("INSERT INTO goods (title, description, price) VALUES ($1, $2, $3)")
        .bind(&payload.title)
        .bind(&payload.description)
        .bind(payload.price)
        .execute(&pool)
        .await;

    match result {
        Ok(_) => (StatusCode::CREATED, "OK").into_response(),
        Err(_) => StatusCode::INTERNAL_SERVER_ERROR.into_response(),
    }
}

#[tokio::main]
async fn main() {
    let database_url = std::env::var("DATABASE_URL").expect("DATABASE_URL must be set");

    let connect_options = PgConnectOptions::from_str(&database_url)
        .expect("invalid DATABASE_URL")
        .ssl_mode(PgSslMode::Disable);

    let pool = PgPoolOptions::new()
        .max_connections(100)
        .min_connections(10)
        .acquire_timeout(Duration::from_secs(5))
        .connect_with(connect_options)
        .await
        .expect("failed to connect to database");

    let app = Router::new()
        .route("/health", get(health))
        .route("/goods", post(create_good))
        .with_state(pool);

    let addr = SocketAddr::from(([0, 0, 0, 0], 8000));
    let listener = tokio::net::TcpListener::bind(addr)
        .await
        .expect("failed to bind");
    axum::serve(listener, app).await.expect("server error");
}
