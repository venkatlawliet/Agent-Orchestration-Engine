import plotext as plt
import time

tool_definition = {
    "name": "cli_plot",
    "description": (
        "Render terminal-based charts and graphs using plotext. "
        "Visualize data directly in the terminal with support for line, scatter, bar, histogram, "
        "datetime plots, log-scales, subplots, styling, and streaming animations."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "data": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "x": {"type": "array", "items": {"type": ["number", "string"]}},
                        "y": {"type": "array", "items": {"type": "number"}},
                        "label": {"type": "string"},
                        "type": {
                            "type": "string",
                            "enum": ["line", "scatter", "bar", "hist"],
                        },
                        "yaxis": {"type": "string", "enum": ["left", "right"]},
                        "color": {"type": "string"},
                        "marker": {"type": "string"},
                        "fill": {"type": "boolean"},
                    },
                    "required": ["y", "type"],
                },
                "description": "List of data series to visualize.",
            },
            "style": {
                "type": "object",
                "properties": {
                    "width": {"type": "integer"},
                    "height": {"type": "integer"},
                    "title": {"type": "string"},
                    "xlabel": {"type": "string"},
                    "ylabel": {"type": "array", "items": {"type": "string"}},
                    "grid": {"type": "array", "items": {"type": "boolean"}},
                    "xscale": {"type": "string"},
                    "yscale": {"type": "string"},
                },
                "description": "Styling and formatting options.",
            },
            "stream": {
                "type": "object",
                "properties": {
                    "frames": {"type": "integer"},
                    "interval": {"type": "number"},
                    "clear_terminal": {"type": "boolean"},
                },
                "description": "Enable streaming animation mode.",
            },
        },
        "required": ["data"],
    },
}


def handle_call(input_data):
    try:
        plt.clear_figure()
        series_list = input_data["data"]
        plot_style = input_data.get("style", {})
        streaming_config = input_data.get("stream")

        if plot_style.get("width") and plot_style.get("height"):
            plt.plotsize(plot_style["width"], plot_style["height"])
        if plot_style.get("title"):
            plt.title(plot_style["title"])
        if plot_style.get("xlabel"):
            plt.xlabel(plot_style["xlabel"])
        if plot_style.get("ylabel"):
            y_labels = plot_style["ylabel"]
            plt.ylabel(y_labels[0], *(y_labels[1:] if len(y_labels) > 1 else []))
        if plot_style.get("grid"):
            plt.grid(*plot_style["grid"])
        if plot_style.get("xscale"):
            plt.xscale(plot_style["xscale"])
        if plot_style.get("yscale"):
            plt.yscale(plot_style["yscale"])

        for data_series in series_list:
            plot_function = {
                "line": plt.plot,
                "scatter": plt.scatter,
                "bar": plt.bar,
                "hist": plt.hist,
            }[data_series["type"]]

            function_args = []
            if "x" in data_series:
                function_args.append(data_series["x"])
            function_args.append(data_series["y"])

            function_kwargs = {}
            for option_key in ("label", "yaxis", "color", "marker"):
                if data_series.get(option_key):
                    function_kwargs[option_key] = data_series[option_key]
            if data_series.get("fill"):
                function_kwargs["fillx" if data_series["type"] in ("line", "scatter") else "fill"] = True

            plot_function(*function_args, **function_kwargs)

        if streaming_config:
            frame_count = streaming_config.get("frames", 1)
            frame_interval = streaming_config.get("interval", 0.1)
            should_clear_terminal = streaming_config.get("clear_terminal", True)

            for _ in range(frame_count):
                if should_clear_terminal:
                    plt.clear_terminal()
                plt.show()
                time.sleep(frame_interval)
                plt.clear_data()
        else:
            plt.show()

        return {"status": "Rendered successfully."}

    except Exception as plot_error:
        return {"error": f"Plotting failed: {plot_error}"}