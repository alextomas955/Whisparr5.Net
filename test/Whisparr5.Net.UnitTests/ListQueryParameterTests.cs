// Hand-written test code. See CLAUDE.md, section "Generated vs hand-written".

#nullable enable

using System.Collections;
using System.Reflection;
using Microsoft.Extensions.DependencyInjection;
using Whisparr5.Net.Api;
using Whisparr5.Net.Client;
using Whisparr5.Net.Extensions;
using Whisparr5.Net.Model;

namespace Whisparr5.Net.UnitTests
{
    /// <summary>
    /// Whisparr binds a list in the query only from a repeated parameter name. It refuses joined
    /// numbers and reads joined strings as one value.
    /// </summary>
    public sealed class ListQueryParameterTests
    {
        [Fact]
        public async Task Two_values_repeat_the_name()
        {
            Assert.Equal(
                "/api/v5/history?page=1&eventType=3&eventType=4",
                await TargetOf<IHistoryApi>(api => api.GetHistoryAsync(page: 1, eventType: new List<int> { 3, 4 })));
        }

        [Fact]
        public async Task One_value_is_sent_once()
        {
            Assert.Equal(
                "/api/v5/history?page=1&eventType=3",
                await TargetOf<IHistoryApi>(api => api.GetHistoryAsync(page: 1, eventType: new List<int> { 3 })));
        }

        [Fact]
        public async Task An_omitted_list_sends_nothing()
        {
            Assert.Equal(
                "/api/v5/history?page=1",
                await TargetOf<IHistoryApi>(api => api.GetHistoryAsync(page: 1)));
        }

        [Fact]
        public async Task An_empty_list_sends_nothing()
        {
            Assert.Equal(
                "/api/v5/history?page=1",
                await TargetOf<IHistoryApi>(api => api.GetHistoryAsync(page: 1, eventType: new List<int>())));
        }

        [Fact]
        public async Task Enum_values_are_sent_by_their_wire_names()
        {
            Assert.Equal(
                "/api/v5/blocklist?protocols=usenet&protocols=torrent",
                await TargetOf<IBlocklistApi>(api => api.GetBlocklistAsync(
                    protocols: new List<DownloadProtocol> { DownloadProtocol.Usenet, DownloadProtocol.Torrent })));
        }

        [Fact]
        public async Task A_comma_or_an_ampersand_inside_a_value_does_not_split_it()
        {
            Assert.Equal(
                "/api/v5/history?movieTitle=One%2c+Two&movieTitle=Three+%26+Four",
                await TargetOf<IHistoryApi>(api => api.GetHistoryAsync(
                    movieTitle: new List<string> { "One, Two", "Three & Four" })));
        }

        /// <summary>
        /// Every generated operation that takes an optional list in the query, so an operation a later
        /// specification adds is covered without a new test.
        /// </summary>
        public static TheoryData<string, string> OperationsWithAListInTheQuery()
        {
            TheoryData<string, string> operations = new();

            foreach (MethodInfo method in typeof(IApi).Assembly.GetTypes()
                .Where(type => type.IsInterface && typeof(IApi).IsAssignableFrom(type))
                .SelectMany(type => type.GetMethods())
                .Where(method => method.GetParameters().Any(IsList)))
            {
                operations.Add(method.DeclaringType!.FullName!, method.Name);
            }

            return operations;
        }

        [Theory]
        [MemberData(nameof(OperationsWithAListInTheQuery))]
        public async Task Every_list_parameter_repeats_its_name(string api, string operation)
        {
            MethodInfo method = typeof(IApi).Assembly.GetType(api)!.GetMethod(operation)!;
            Dictionary<string, string?[]> expected = new();
            List<object?> arguments = new();

            foreach (ParameterInfo parameter in method.GetParameters())
            {
                if (!IsList(parameter))
                {
                    arguments.Add(Type.Missing);
                    continue;
                }

                Type listType = parameter.ParameterType.GetGenericArguments()[0];
                IList values = (IList)Activator.CreateInstance(listType)!;

                foreach (object value in TwoValues(listType.GetGenericArguments()[0]))
                {
                    values.Add(value);
                }

                arguments.Add(Activator.CreateInstance(parameter.ParameterType, values));
                expected.Add(
                    parameter.Name!,
                    values.Cast<object>().Select(value => ClientUtils.ParameterToString(value)).ToArray());
            }

            string target = await TargetOf(
                method.DeclaringType!,
                client => (Task)method.Invoke(
                    client, BindingFlags.OptionalParamBinding, null, arguments.ToArray(), null)!);
            ILookup<string, string> sent = target[(target.IndexOf('?', StringComparison.Ordinal) + 1)..]
                .Split('&')
                .Select(pair => pair.Split('='))
                .ToLookup(pair => pair[0], pair => Uri.UnescapeDataString(pair[1]));

            Assert.All(expected, parameter => Assert.Equal(parameter.Value, sent[parameter.Key]));
        }

        private static bool IsList(ParameterInfo parameter) =>
            parameter.ParameterType is { IsGenericType: true } option
            && option.GetGenericTypeDefinition() == typeof(Option<>)
            && option.GetGenericArguments()[0] is { IsGenericType: true } list
            && list.GetGenericTypeDefinition() == typeof(List<>);

        private static IEnumerable<object> TwoValues(Type type) =>
            type == typeof(string) ? ["a,b", "c&d"]
            : type == typeof(int) ? [3, 4]
            : Enum.GetValues(type).Cast<object>().Take(2);

        private static Task<string> TargetOf<TApi>(Func<TApi, Task> call) =>
            TargetOf(typeof(TApi), client => call((TApi)client));

        /// <summary>The path and query the client puts on the request line.</summary>
        private static async Task<string> TargetOf(Type api, Func<object, Task> call)
        {
            using LoopbackCapture capture = new();

            ServiceCollection services = new();
            services.AddWhisparr5(new Whisparr5Options
            {
                BaseUrl = capture.BaseUrl,
                ApiKey = "SENTINEL-Key-123",
            });

            await using ServiceProvider provider = services.BuildServiceProvider();
            await call(provider.GetRequiredService(api));

            return (await capture.FirstRequest).Split(' ')[1];
        }
    }
}
