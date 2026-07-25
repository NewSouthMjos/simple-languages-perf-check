using Dapper;
using FluentValidation;
using Npgsql;

var builder = WebApplication.CreateBuilder(args);

builder.WebHost.UseUrls("http://0.0.0.0:8000");

var databaseUrl = Environment.GetEnvironmentVariable("DATABASE_URL")
    ?? throw new InvalidOperationException("DATABASE_URL is required");
var connectionString = ToNpgsqlConnectionString(databaseUrl);

builder.Services.AddSingleton(NpgsqlDataSource.Create(connectionString));
builder.Services.AddValidatorsFromAssemblyContaining<CreateGoodRequestValidator>();

var app = builder.Build();

app.MapGet("/health", () => Results.Text("OK"));

app.MapPost("/goods", async (
    CreateGoodRequest? body,
    IValidator<CreateGoodRequest> validator,
    NpgsqlDataSource dataSource) =>
{
    if (body is null)
    {
        return Results.Text(string.Empty, statusCode: StatusCodes.Status400BadRequest);
    }

    var validation = await validator.ValidateAsync(body);
    if (!validation.IsValid)
    {
        return Results.Text(string.Empty, statusCode: StatusCodes.Status400BadRequest);
    }

    await using var connection = await dataSource.OpenConnectionAsync();
    await connection.ExecuteAsync(
        """
        INSERT INTO goods (title, description, price)
        VALUES (@Title, @Description, @Price)
        """,
        new
        {
            body.Title,
            body.Description,
            body.Price,
        });

    return Results.Text("OK", statusCode: StatusCodes.Status201Created);
});

app.Run();

static string ToNpgsqlConnectionString(string url)
{
    if (!url.StartsWith("postgres://", StringComparison.OrdinalIgnoreCase)
        && !url.StartsWith("postgresql://", StringComparison.OrdinalIgnoreCase))
    {
        return url;
    }

    var uri = new Uri(url);
    var userInfo = uri.UserInfo.Split(':', 2);
    var username = Uri.UnescapeDataString(userInfo[0]);
    var password = userInfo.Length > 1 ? Uri.UnescapeDataString(userInfo[1]) : string.Empty;
    var database = uri.AbsolutePath.TrimStart('/');

    return new NpgsqlConnectionStringBuilder
    {
        Host = uri.Host,
        Port = uri.Port > 0 ? uri.Port : 5432,
        Username = username,
        Password = password,
        Database = database,
    }.ConnectionString;
}

public sealed record CreateGoodRequest(string? Title, string? Description, int Price);

public sealed class CreateGoodRequestValidator : AbstractValidator<CreateGoodRequest>
{
    public CreateGoodRequestValidator()
    {
        RuleFor(x => x.Title).NotNull().Length(1, 100);
        RuleFor(x => x.Description).NotNull().MaximumLength(500);
        RuleFor(x => x.Price).GreaterThan(0);
    }
}
